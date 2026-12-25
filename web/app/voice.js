export async function record(callback, fail) {
  const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
  const chunks = [];
  let recorder;
  const release = () => stream.getTracks().forEach((t) => t.stop());
  try {
    recorder = new MediaRecorder(stream);
  } catch (error) {
    release();
    throw error;
  }
  recorder.ondataavailable = (e) => chunks.push(e.data);
  recorder.onstop = async () => {
    stream.getTracks().forEach((t) => t.stop());
    try {
      const ctx = new AudioContext({ sampleRate: 16000 });
      const sound = await ctx.decodeAudioData(
        await new Blob(chunks).arrayBuffer(),
      );
      await ctx.close();
      const pcm = sound.getChannelData(0);
      const out = new DataView(new ArrayBuffer(44 + 2 * pcm.length));
      const put = (offset, str) =>
        [...str].forEach((c, i) => out.setUint8(offset + i, c.charCodeAt(0)));
      const num = (offset, value) => out.setUint32(offset, value, true);
      put(0, "RIFF");
      num(4, 36 + 2 * pcm.length);
      put(8, "WAVEfmt ");
      num(16, 16);
      num(20, 65537);
      num(24, sound.sampleRate);
      num(28, sound.sampleRate * 2);
      num(32, 1048578);
      put(36, "data");
      num(40, 2 * pcm.length);
      pcm.forEach((v, i) =>
        out.setInt16(44 + 2 * i, Math.min(1, Math.max(-1, v)) * 32767, true),
      );
      await callback(out.buffer);
    } catch (e) {
      fail(e);
    }
  };
  try {
    recorder.start();
  } catch (error) {
    release();
    throw error;
  }
  const end = () => {
    if (recorder.state === "recording") recorder.stop();
  };
  setTimeout(end, 30000);
  return end;
}

// Opt-in retry, never reuse or silently forward the previous recording.
export function browserDictation(done, fail) {
  const Recognition =
    window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!Recognition)
    throw Error("Browser dictation unavailable. Type your request instead.");
  const speech = new Recognition();
  speech.lang = "en-IN";
  speech.interimResults = false;
  let text = "",
    problem = "";
  speech.onresult = (e) => {
    text = e.results[0][0].transcript.trim();
  };
  speech.onerror = () => {
    problem = "Speech unavailable. Check browser permissions or type instead.";
  };
  const timer = setTimeout(() => speech.stop(), 30000);
  speech.onend = () => {
    clearTimeout(timer);
    if (text) done(text);
    else fail(problem || "No speech detected.");
  };
  try {
    speech.start();
  } catch (error) {
    clearTimeout(timer);
    throw error;
  }
  return () => speech.stop();
}
