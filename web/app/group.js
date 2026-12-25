"use client";
import { useState, useEffect, useRef } from "react";
import { Users, Copy, Minus, Plus } from "lucide-react";
import { dishPhoto } from "./experience";

export function Group({ api, room, save, finish }) {
  const [data, set] = useState(null),
    [error, fail] = useState(""),
    [busy, lock] = useState(false),
    [copied, copy] = useState(false);
  const serial = useRef(0);
  async function update(action, fields = {}) {
    const id = ++serial.current;
    if (action !== "view") {
      lock(true);
      fail("");
    }
    try {
      const result = await api("groups", "POST", {
        action,
        room,
        revision: data?.revision,
        ...fields,
      });
      if (id !== serial.current) return;
      if (result.closed || result.imported) {
        finish(result.imported);
        return;
      }
      if (result.room !== room) save(result.room);
      set(result);
      if (action === "view")
        fail((old) => (old.startsWith("Connection") ? "" : old));
    } catch (e) {
      if (id === serial.current) fail(e.message);
    } finally {
      if (action !== "view") lock(false);
    }
  }
  useEffect(() => {
    if (!room || busy) return;
    update("view");
    const timer = setInterval(() => update("view"), 5000);
    return () => clearInterval(timer);
  }, [room, busy]);
  if (!room)
    return (
      <section className="party">
        <Users size={42} />
        <h3>One restaurant, everyone’s picks</h3>
        <p>
          Keep your cart private. Share a 30-minute link with friends in your
          city. Signed-in friends see the restaurant and group picks. Only you
          can move picks to your cart and confirm checkout.
        </p>
        <button
          className="primary"
          disabled={busy}
          onClick={() => update("create")}
        >
          Create invite
        </button>
        <small>Creating a new invite replaces your previous link.</small>
        {error && <p role="alert">{error}</p>}
      </section>
    );
  const link = location.origin + "/#group=" + room;
  return (
    <section className="party">
      {error && <p role="alert">{error}</p>}
      {!data && !error && <p>Opening the shared menu…</p>}
      {data && (
        <>
          <div className="invite">
            <b>{data.restaurant}</b>
            <p>
              {data.host ? "Hosting" : "Joining"} · Open until{" "}
              {new Date(data.expires).toLocaleTimeString([], {
                hour: "2-digit",
                minute: "2-digit",
              })}
            </p>
            {data.host && (
              <>
                <input
                  aria-label="Invite link"
                  value={link}
                  readOnly
                  onFocus={(e) => e.target.select()}
                />
                <button
                  className="link"
                  onClick={async () => {
                    try {
                      await navigator.clipboard.writeText(link);
                      copy(true);
                    } catch {
                      fail(
                        "Select the invite link above and copy it manually.",
                      );
                    }
                  }}
                >
                  <Copy size={16} />
                  {copied ? "Link copied" : "Copy invite link"}
                </button>
              </>
            )}
          </div>
          <div className="row">
            <b>Shared picks</b>
            <b>₹{data.extra}</b>
          </div>
          {!data.entries.length && (
            <p>No picks yet. Choose below to get started.</p>
          )}
          {data.entries.map((e, i) => (
            <div className="row" key={i}>
              <span>
                {e.mine ? "You" : "Friend"} · {e.qty} × {e.name}
              </span>
              <span>₹{e.amount}</span>
              {e.mine && (
                <button
                  className="link"
                  disabled={busy}
                  onClick={() => update("set", { dish: e.id, qty: 0 })}
                >
                  Remove
                </button>
              )}
            </div>
          ))}
          {data.host && (
            <>
              <button
                className="primary"
                disabled={busy || !data.extra}
                onClick={() => update("import")}
              >
                Move picks to cart · ₹{data.total} total
              </button>
              <small>
                This closes the link. Review the combined cart before ordering.
              </small>
              <button
                className="link"
                disabled={busy}
                onClick={() => update("close")}
              >
                Close invite without adding
              </button>
            </>
          )}
          <h3>Choose your dishes</h3>
          <small>
            Filtered for you and the host. Other people’s picks may contain your
            allergens. Check before sharing food.
          </small>
          {!data.menu.length && <p>No compatible dishes here.</p>}
          {data.menu.map((d) => (
            <div key={d.id} className="pick">
              <img src={dishPhoto(d.name)} alt="" />
              <div>
                <b>{d.name}</b>
                <small>
                  ₹{d.price} · {d.veg_type} ·{" "}
                  {d.allergens.length
                    ? "Contains " + d.allergens.join(", ")
                    : "No listed allergens"}
                </small>
              </div>
              <div className="step">
                {d.qty > 0 && (
                  <>
                    <button
                      disabled={busy}
                      aria-label={"Decrease " + d.name}
                      onClick={() =>
                        update("set", { dish: d.id, qty: d.qty - 1 })
                      }
                    >
                      <Minus />
                    </button>
                    {d.qty}
                  </>
                )}
                <button
                  aria-label={"Pick " + d.name}
                  disabled={busy || d.qty >= 20}
                  onClick={() => update("set", { dish: d.id, qty: d.qty + 1 })}
                >
                  <Plus />
                </button>
              </div>
            </div>
          ))}
        </>
      )}
      <button className="link" disabled={busy} onClick={() => finish(false)}>
        Forget link on this device
      </button>
    </section>
  );
}
