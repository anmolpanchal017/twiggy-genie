"use client";
import { loadCatalogue } from "./catalogRetry.mjs";
import { useState, useEffect, useRef } from "react";
import {
  Sparkles,
  ShoppingBag,
  MapPin,
  ChevronDown,
  ChevronRight,
  Heart,
  Compass,
  ReceiptText,
  Search,
  Mic,
  ArrowUp,
  SlidersHorizontal,
  Star,
  Clock3,
  X,
  Plus,
  Minus,
  Leaf,
  UserRound,
  Flame,
  Wallet,
  ShieldCheck,
  Volume2,
  Square,
  ArrowRight,
  CircleAlert,
  LogOut,
} from "lucide-react";
import {
  Enter,
  Menu,
  Progress,
  Choice,
  Review,
  AccountTop,
  photos,
  dishPhoto,
} from "./experience";
import { Group } from "./group";
import { Users } from "lucide-react";
import { record, browserDictation } from "./voice";
const centers = {
  Bengaluru: [12.9716, 77.5946],
  Mumbai: [19.076, 72.8777],
  Delhi: [28.6139, 77.209],
  Hyderabad: [17.385, 78.4867],
  Chennai: [13.0827, 80.2707],
  Pune: [18.5204, 73.8567],
};
const cuisines = [
  "North Indian",
  "South Indian",
  "Chinese",
  "Street Food",
  "Desserts",
  "Healthy",
  "Biryani",
  "Seafood",
];
const pics = {
  Biryani: 0,
  "North Indian": 1,
  "South Indian": 2,
  Chinese: 3,
  "Street Food": 4,
  Desserts: 5,
  Healthy: 6,
  Seafood: 8,
};
const diets = {
  veg: "Vegetarian",
  jain: "Jain",
  eggetarian: "Eggetarian",
  nonveg: "All dishes",
};
const guest = {
  city: "Bengaluru",
  diet: "veg",
  default_budget: 500,
  allergens: [],
  address: "",
};
async function api(path, method = "GET", body, signal) {
  const res = await fetch("/api/" + path, {
    signal,
    method,
    headers: {
      "Content-Type":
        body instanceof ArrayBuffer ? "audio/wav" : "application/json",
      "x-twiggy": "web",
    },
    body: body instanceof ArrayBuffer ? body : JSON.stringify(body),
    cache: "no-store",
  }).catch((error) => {
    if (error instanceof TypeError) error.status = 0;
    throw error;
  });
  if (res.status === 401 && path !== "profile" && !path.startsWith("auth/")) {
    location.reload();
    throw Error("Please sign in again.");
  }
  if (res.ok && path === "web/chat") return res;
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const error = Error(
      Array.isArray(data.detail)
        ? data.detail[0].msg
        : data.detail || "Something went wrong. Please try again.",
    );
    error.status = res.status;
    throw error;
  }
  return data;
}
function Logo() {
  return (
    <span className="brand">
      <svg width="40" height="40" viewBox="0 0 44 44" fill="none" aria-hidden>
        <path
          d="M2 24C2 13 9 6 21 6S40 14 40 25 31 42 21 42c-4 0-7-1-10-2l-8 2 2-8Q2 30 2 24"
          fill="#116443"
        />
        <path
          d="M11 24q1-5 5 0M23 24q2-5 5 0m-13 5q5 6 10 0"
          stroke="white"
          strokeWidth="2.3"
          strokeLinecap="round"
        />
        <path
          d="M34 0Q35 9 44 10 35 11 34 20 33 11 24 10 33 9 34 0"
          fill="#ffc749"
          stroke="white"
          strokeWidth="1.5"
        />
      </svg>
      Twiggy <i>Genie</i>
    </span>
  );
}
export default function Page() {
  const [user, U] = useState(null),
    [prefs, P] = useState(guest),
    [city, C] = useState("Bengaluru"),
    [tab, T] = useState("Discover"),
    [panel, M] = useState(""),
    [saved, S] = useState([]),
    [rows, R] = useState(null),
    [catalogStatus, setCatalogStatus] = useState(""),
    [menu, D] = useState(null),
    [cart, K] = useState(null),
    [orders, O] = useState([]),
    [tracking, A] = useState(null),
    [error, E] = useState(""),
    [text, F] = useState(""),
    [chat, H] = useState([]),
    [answer, B] = useState({}),
    [busy, W] = useState(false),
    [mode, L] = useState("Sign in"),
    [cuisine, I] = useState(""),
    [filters, G] = useState({}),
    [query, Q] = useState(""),
    [recording, V] = useState(false),
    [ready, Y] = useState(false),
    [retry, J] = useState(0);
  const [toast, notify] = useState("");
  const [hiddenOrder, hide] = useState(null);
  const scrollY = useRef(0);
  function back() {
    D(null);
    requestAnimationFrame(() => window.scrollTo(0, scrollY.current));
  }
  useEffect(() => {
    if (!toast) return;
    const t = setTimeout(() => notify(""), 2400);
    return () => clearTimeout(t);
  }, [toast]);
  const thread = useRef(null),
    stop = useRef(null),
    bottom = useRef(null),
    pending = useRef(null),
    modal = useRef(null);
  const [room, setRoom] = useState(null);
  const joining = useRef(false);
  function saveRoom(id) {
    setRoom(id);
    if (id) sessionStorage.setItem("tg-group", id);
    else sessionStorage.removeItem("tg-group");
  }
  useEffect(() => {
    const read = () => {
      const found = location.hash.match(/^#group=([0-9a-f-]{36})$/i);
      if (found) {
        joining.current = true;
        saveRoom(found[1]);
        history.replaceState(null, "", location.pathname);
      } else setRoom(sessionStorage.getItem("tg-group"));
    };
    read();
    addEventListener("hashchange", read);
    return () => removeEventListener("hashchange", read);
  }, []);
  useEffect(() => {
    if (!ready || !joining.current || !room) return;
    if (!user) {
      if (!panel) auth(null);
      return;
    }
    if (!user.address || !user.city) return;
    joining.current = false;
    show("Group order");
  }, [user, ready, room]);
  const cityName = user?.city || city;
  const key = "twiggy-saved-" + (user?.id || "guest");
  const show = (name) => {
    E("");
    M(name);
  };
  const reset = () => {
    thread.current = crypto.randomUUID();
    B({});
    H([]);
  };
  async function run(fn) {
    if (busy) return;
    E("");
    W(true);
    try {
      await fn();
    } catch (e) {
      E(e.message);
    } finally {
      W(false);
    }
  }
  useEffect(() => {
    reset();
    api("profile")
      .then((u) => {
        U(u);
        if (!u.city || !u.address) {
          P({ ...guest, ...u, city: u.city || guest.city });
          M("Preferences");
        }
      })
      .catch(() => {})
      .finally(() => Y(true));
  }, []);
  useEffect(() => {
    S(JSON.parse(localStorage.getItem(key) || "[]"));
  }, [key]);
  useEffect(() => {
    if (panel) {
      modal.current?.showModal();
      document.body.style.overflow = "hidden";
    }
    return () => {
      document.body.style.overflow = "";
    };
  }, [panel]);
  useEffect(() => {
    if (panel === "Ask Genie")
      bottom.current?.scrollIntoView({ block: "nearest" });
  }, [chat, panel]);
  useEffect(() => {
    if (!ready || (user && !user.city)) return;
    let active = true;
    const controller = new AbortController();
    let slow;
    const timer = setTimeout(
      () => {
        R(null);
        setCatalogStatus("");
        slow = setTimeout(() => setCatalogStatus("slow"), 4000);
        const p = new URLSearchParams({
          ...filters,
          ...(!user ? { city } : {}),
          ...(cuisine ? { cuisine } : {}),
          ...(query.trim() ? { query: query.trim() } : {}),
        });
        loadCatalogue(
          (user ? "restaurants" : "web/browse") + "?" + p,
          api,
          controller.signal,
          () => {
            clearTimeout(slow);
            if (active) setCatalogStatus("retrying");
          },
        )
          .then((v) => {
            if (!active) return;
            if (!Array.isArray(v.restaurants)) throw Error("Invalid catalogue");
            setCatalogStatus("");
            R(v.restaurants);
          })
          .catch((e) => {
            if (!active) return;
            setCatalogStatus("failed");
            if (e.status >= 400 && e.status < 500) E(e.message);
            R([]);
          })
          .finally(() => clearTimeout(slow));
      },
      query ? 250 : 0,
    );
    return () => {
      active = false;
      controller.abort();
      clearTimeout(slow);
      clearTimeout(timer);
    };
  }, [ready, user, city, cuisine, filters, query, retry]);
  useEffect(() => {
    if (!user) return;
    let valid = true;
    const load = () =>
      api("cart")
        .then((v) => {
          if (valid) K(v);
        })
        .catch((e) => {
          if (valid) E(e.message);
        });
    load();
    const timer = setInterval(() => {
      if (!document.hidden) load();
    }, 10000);
    return () => {
      valid = false;
      clearInterval(timer);
    };
  }, [user]);
  const liveId =
    tracking && !["DELIVERED", "CANCELLED"].includes(tracking.status)
      ? tracking.order_id
      : null;
  useEffect(() => {
    if (!liveId) return;
    let active = true,
      timer;
    const push = (data) => {
      if (active)
        A((prev) =>
          prev?.order_id === liveId &&
          !["DELIVERED", "CANCELLED"].includes(prev.status)
            ? data
            : prev,
        );
    };
    const stream = new EventSource("/api/web/orders/" + liveId + "/events");
    stream.onmessage = (e) => push(JSON.parse(e.data));
    stream.onerror = () => {
      stream.close();
      if (!active || timer) return;
      timer = setInterval(
        () =>
          api("orders/" + liveId + "/track")
            .then(push)
            .catch(() => {}),
        5000,
      );
    };
    return () => {
      active = false;
      stream.close();
      clearInterval(timer);
    };
  }, [liveId]);
  useEffect(() => {
    if (!user) return;
    let current = true;
    api("orders")
      .then(async (rows) => {
        const recent = rows.find(
          (o) => !["DELIVERED", "CANCELLED"].includes(o.status),
        );
        if (recent) {
          const data = await api("orders/" + recent.order_id + "/track");
          if (current && !["DELIVERED", "CANCELLED"].includes(data.status))
            A((prev) => prev || data);
        }
      })
      .catch(() => {});
    return () => {
      current = false;
    };
  }, [user?.id]);
  function profile() {
    P({ ...guest, ...user, city: cityName });
    show("Preferences");
  }
  function auth(action) {
    pending.current = action;
    L("Sign in");
    P({ ...guest, city: cityName });
    show("Account");
  }
  function requireUser(action) {
    if (!user) return auth(action);
    if (!user.address || !user.city) return profile();
    action();
  }
  function navigate(t) {
    D(null);
    window.scrollTo(0, 0);
    if (t === "Orders")
      return requireUser(() =>
        run(async () => {
          O(await api("orders"));
          T(t);
          show("");
        }),
      );
    T(t);
    show("");
    I("");
    G({});
    Q("");
  }
  async function login(e) {
    e.preventDefault();
    const values = Object.fromEntries(new FormData(e.currentTarget));
    await run(async () => {
      let res =
        mode === "Try demo"
          ? await api("eval/token", "POST", {
              city: prefs.city,
              diet: prefs.diet,
              budget: prefs.default_budget,
              allergens: prefs.allergens,
            })
          : await api(
              "auth/" + (mode === "Sign in" ? "login" : "signup"),
              "POST",
              values,
            );
      if (!res.signedIn) {
        L("Sign in");
        E("Confirm your email, then sign in.");
        return;
      }
      const u = await api("profile");
      U(u);
      D(null);
      reset();
      M("");
      if (!u.address || !u.city) {
        P({ ...guest, ...u, city: u.city || city });
        M("Preferences");
        pending.current = null;
        return;
      }
      const act = pending.current;
      pending.current = null;
      if (act) setTimeout(() => act(), 0);
    });
  }
  async function save(e) {
    e.preventDefault();
    run(async () => {
      D(null);
      if (!user) {
        C(prefs.city);
        show("");
        return;
      }
      const { address, city, diet, allergens, default_budget } = prefs;
      const [lat, lng] =
        user.city === city && user.lat != null
          ? [user.lat, user.lng]
          : centers[city];
      U(
        await api("profile", "PATCH", {
          address,
          city,
          diet,
          allergens,
          default_budget,
          lat,
          lng,
        }),
      );
      reset();
      notify("Preferences saved");
      show("");
    });
  }
  function menuOpen(r) {
    run(async () => {
      const data = await api(
        user
          ? "restaurants/" + r.id + "/menu"
          : "web/browse/" + r.id + "?city=" + city,
      );
      const search = query.trim().toLowerCase().replace(/\s+/g, " ");
      const all = [r.cuisine, r.name].some((x) =>
        x.toLowerCase().includes(search),
      );
      data.dishes = data.dishes.filter(
        (d) =>
          (all || d.name.toLowerCase().includes(search)) &&
          (!filters.veg_only || d.veg_type === "veg") &&
          (!filters.max_price || d.price <= filters.max_price) &&
          (!filters.max_eta || d.eta_minutes <= filters.max_eta) &&
          (!filters.min_spice || d.spice_level >= filters.min_spice),
      );
      scrollY.current = window.scrollY;
      D({ ...data, info: r, cover: images[r.id] });
      window.scrollTo(0, 0);
    });
  }
  function change(id, qty, add = false) {
    requireUser(() =>
      run(async () => {
        const path = "cart/items";
        const c = await api(
          add ? path : path + "/" + id,
          add ? "POST" : qty ? "PATCH" : "DELETE",
          add
            ? { dish_id: id, quantity: 1 }
            : qty
              ? { quantity: qty }
              : undefined,
        );
        K(c);
        reset();
        notify(
          add
            ? "Dish added to cart"
            : qty
              ? "Quantity updated"
              : "Dish removed",
        );
        if (!menu || window.innerWidth <= 980) M("Cart");
      }),
    );
  }
  function ask(msg) {
    const prompt = msg?.trim();
    if (!prompt || busy || recording) return;
    requireUser(() =>
      run(async () => {
        M("Ask Genie");
        F("");
        B({});
        let tools = [],
          spoken,
          reply = "";
        const start = [...chat, { prompt }];
        const update = () =>
          H([...start, { reply, spoken, tools: [...tools] }]);
        update();
        const res = await api("web/chat", "POST", {
          thread: thread.current,
          text: prompt,
        });
        let partial = "";
        const reader = res.body
          .pipeThrough(new TextDecoderStream())
          .getReader();
        while (true) {
          const { value, done } = await reader.read();
          if (done) break;
          const parts = (partial + value).split("\n");
          partial = parts.pop();
          for (const part of parts) {
            if (!part) continue;
            const event = JSON.parse(part);
            if (event.error) {
              reply = event.error;
              update();
              return;
            }
            if (event.tool) tools.push(event.tool);
            if (event.chunk) reply += event.chunk;
            if (event.done) {
              spoken = event.spoken;
              B(event);
              if (event.order) A(await api("orders/" + event.order + "/track"));
            }
            update();
          }
        }
        K(await api("cart"));
      }),
    );
  }
  const [retryVoice, offer] = useState(false);
  const [listening, listen] = useState(false);
  function retryBrowser() {
    try {
      stop.current = browserDictation(
        (value) => {
          V(false);
          listen(false);
          F(value.slice(0, 600));
          offer(false);
          E("");
          notify("Review the transcript before sending");
        },
        (msg) => {
          V(false);
          listen(false);
          E(msg);
        },
      );
      V(true);
      listen(true);
      E("");
    } catch (e) {
      E(e.message);
    }
  }
  function mic() {
    if (recording) {
      stop.current?.();
      return;
    }
    requireUser(async () => {
      try {
        offer(false);
        stop.current = await record(
          async (audio) => {
            V(false);
            await run(async () => {
              try {
                F((await api("web/voice", "POST", audio)).text.slice(0, 600));
                notify("Review the transcript before sending");
              } catch (error) {
                offer(true);
                throw error;
              }
            });
          },
          (err) => {
            V(false);
            offer(true);
            E(err.message);
          },
        );
        V(true);
      } catch {
        offer(true);
        E("Please allow microphone access on HTTPS or localhost.");
      }
    });
  }
  function composer() {
    return (
      <>
        <form
          className="composer"
          onSubmit={(e) => {
            e.preventDefault();
            ask(text);
          }}
        >
          <Sparkles size={21} />
          <input
            aria-label="Ask Genie"
            placeholder="What would you like to eat?"
            value={text}
            maxLength={600}
            onChange={(e) => F(e.target.value)}
          />
          <button
            type="button"
            title="Record with Groq • review before sending"
            aria-label="Record voice"
            onClick={mic}
          >
            {recording ? <Square fill="red" /> : <Mic />}
          </button>
          <button
            className="send"
            aria-label="Send to Genie"
            disabled={busy || recording}
            onClick={() => {
              if (!text.trim()) show("Ask Genie");
            }}
          >
            <ArrowUp size={23} />
          </button>
        </form>
        {retryVoice && !recording && (
          <button type="button" className="voiceRetry" onClick={retryBrowser}>
            Retry with browser speech · audio may go to your browser provider
          </button>
        )}
        {recording && (
          <small>
            {listening ? "Browser dictation" : "Recording with Groq"} · Tap
            stop, then review
          </small>
        )}
      </>
    );
  }
  const count = cart?.total_quantity || 0;
  const seen = new Set();
  const featured = [],
    rest = [];
  for (const row of rows || []) {
    if (seen.has(row.cuisine)) rest.push(row);
    else {
      seen.add(row.cuisine);
      featured.push(row);
    }
  }
  const list = [...featured, ...rest].filter(
    (r) => tab !== "Saved" || saved.includes(r.id),
  );
  const images = photos(list);
  const bag = (
    <div className="bag">
      <div className="row">
        <h2>
          <ShoppingBag /> Your cart
        </h2>
        <span className="count">
          {count} {count === 1 ? "item" : "items"}
        </span>
      </div>
      {user && (count > 0 || room) && (
        <button className="link groupLink" onClick={() => show("Group order")}>
          <Users />
          {room ? "Open group" : "Start group order"}
        </button>
      )}
      {!count ? (
        <div className="empty">
          <img src="/bag.svg" alt="" />
          <strong>Your bag is empty</strong>
          <p>
            Pick a dish or ask Genie to
            <br />
            find something you’ll love.
          </p>
        </div>
      ) : (
        <>
          <h3>{cart.restaurant_name}</h3>
          {cart.items.map((i) => (
            <div className="item" key={i.dish_id}>
              <b className="mini">
                <img src={dishPhoto(i.name)} alt="" />
                {i.name}
              </b>
              <div className="row">
                <span>₹{i.subtotal}</span>
                <div className="step">
                  <button onClick={() => change(i.dish_id, i.quantity - 1)}>
                    <Minus />
                  </button>
                  {i.quantity}
                  <button onClick={() => change(i.dish_id, i.quantity + 1)}>
                    <Plus />
                  </button>
                </div>
              </div>
            </div>
          ))}
          <h3 className="row">
            Total <span>₹{cart.total_amount}</span>
          </h3>
          <progress value={cart.total_amount} max={cart.budget} />
          <p>₹{cart.remaining_budget} left in your budget</p>
          <button
            className="primary"
            disabled={busy}
            onClick={() => ask("preview")}
          >
            Review order <ArrowRight />
          </button>
        </>
      )}
    </div>
  );
  const status = tracking && (
    <Progress
      key={tracking.order_id}
      data={tracking}
      busy={busy}
      dismiss={panel === "Track order" ? null : () => hide(tracking.order_id)}
      cancel={() =>
        run(async () => {
          const data = await api(
            "orders/" + tracking.order_id + "/cancel",
            "POST",
            { reason: "Cancelled by user" },
          );
          A(data);
          notify("Order cancelled");
        })
      }
    />
  );
  const activeStatus = tracking?.order_id !== hiddenOrder ? status : null;
  const notice = error && (
    <div role="alert">
      <CircleAlert />
      {error}
      <button
        onClick={() => {
          E("");
          J(retry + 1);
        }}
      >
        <X />
      </button>
    </div>
  );
  const fields = (
    <>
      <label>
        Delivery city
        <select
          value={prefs.city}
          onChange={(e) => P({ ...prefs, city: e.target.value })}
        >
          {Object.keys(centers).map((c) => (
            <option key={c}>{c}</option>
          ))}
        </select>
      </label>
      {(user || (mode === "Try demo" && panel === "Account")) && (
        <>
          {user && (
            <label>
              Delivery address
              <input
                required
                value={prefs.address}
                onChange={(e) => P({ ...prefs, address: e.target.value })}
              />
            </label>
          )}
          <label>
            Diet
            <select
              value={prefs.diet}
              onChange={(e) => P({ ...prefs, diet: e.target.value })}
            >
              {Object.entries(diets).map(([v, t]) => (
                <option key={v} value={v}>
                  {t}
                </option>
              ))}
            </select>
          </label>
          <label>
            Budget in ₹
            <input
              type="number"
              required
              min="1"
              value={prefs.default_budget || ""}
              onChange={(e) => P({ ...prefs, default_budget: +e.target.value })}
            />
          </label>
          <b>Allergens to avoid</b>
          <div className="pills">
            {[
              "peanut",
              "tree_nut",
              "dairy",
              "egg",
              "gluten",
              "soy",
              "shellfish",
            ].map((a) => (
              <button
                type="button"
                key={a}
                className={prefs.allergens.includes(a) ? "active" : ""}
                onClick={() =>
                  P({
                    ...prefs,
                    allergens: prefs.allergens.includes(a)
                      ? prefs.allergens.filter((i) => i !== a)
                      : [...prefs.allergens, a],
                  })
                }
              >
                {a.replace("_", " ")}
              </button>
            ))}
          </div>
        </>
      )}
    </>
  );
  return (
    <>
      {toast && !panel && (
        <div className="busy" role="status">
          {toast}
        </div>
      )}
      <header>
        <div className="wrap top">
          <button onClick={() => navigate("Discover")}>
            <Logo />
          </button>
          <span className="line" />
          <button className="loc" onClick={profile}>
            <MapPin />
            {cityName}
            <ChevronDown size={15} />
          </button>
          <nav>
            {[
              ["Discover", Compass],
              ["Saved", Heart],
              ["Orders", ReceiptText],
            ].map(([t, Icon]) => (
              <button
                key={t}
                className={tab === t ? "current" : ""}
                onClick={() => navigate(t)}
              >
                <Icon />
                {t}
              </button>
            ))}
          </nav>
          <button
            className="profile"
            aria-label={user ? "My profile" : "Sign in"}
            onClick={() => (user ? profile() : auth(null))}
          >
            <UserRound />
            {user ? (user.full_name || "Profile").split(" ")[0] : "Sign in"}
          </button>
          <button
            className="mobile"
            aria-label="Open cart"
            onClick={() => show("Cart")}
          >
            <ShoppingBag />
            {count}
          </button>
        </div>
      </header>
      <main className="wrap">
        {!panel && notice}
        {busy && !panel && (
          <div className="busy" role="status">
            Working…
          </div>
        )}
        <div className="grid">
          <div className="left">
            {menu ? (
              <Menu
                menu={menu}
                close={back}
                change={change}
                user={user}
                busy={busy}
                cart={cart}
              />
            ) : (
              <>
                {tab === "Discover" && (
                  <>
                    <section className="hero">
                      <div className="orbit" />
                      <img
                        className="heroFood"
                        src="/food0.webp"
                        alt="Paneer biryani with saffron and mint"
                      />
                      <span className="spark">✦</span>
                      <span className="spark small">✧</span>
                      <div className="inside">
                        <div className="eyebrow">
                          <Sparkles size={16} /> AI FOOD ASSISTANT
                        </div>
                        <h1>
                          What are you
                          <br />
                          <em>craving today?</em>
                        </h1>
                        {composer()}
                        <div className="suggestions">
                          {[
                            ["Something spicy", Flame, "Show spicy food"],
                            ["Under ₹300", Wallet, "Show veg lunch under 300"],
                            ["In 30 min", Clock3, "Show lunch in 30 minutes"],
                          ].map(([t, Icon, q]) => (
                            <button key={t} onClick={() => ask(q)}>
                              <Icon />
                              {t}
                            </button>
                          ))}
                        </div>
                      </div>
                    </section>
                    <div className="row heading">
                      <h2>Explore by cuisine</h2>
                      <button
                        className="link"
                        onClick={() => {
                          I("");
                          show("Cuisines");
                        }}
                      >
                        View all <ChevronRight />
                      </button>
                    </div>
                    <div className="cuisines">
                      {cuisines.slice(0, 6).map((c) => (
                        <button
                          key={c}
                          className={cuisine === c ? "picked" : ""}
                          onClick={() => I(cuisine === c ? "" : c)}
                        >
                          <img alt="" src={"/food" + pics[c] + ".webp"} />
                          {c}
                        </button>
                      ))}
                    </div>
                  </>
                )}
                {tab !== "Orders" ? (
                  <>
                    <div className="row heading">
                      <h2>
                        {tab === "Saved"
                          ? "Saved restaurants"
                          : cuisine || "Restaurants near you"}
                      </h2>
                      <div className="actions">
                        <button
                          aria-label="Search restaurants"
                          onClick={() => show("Search")}
                        >
                          <Search />
                        </button>
                        <button onClick={() => show("Filters")}>
                          <SlidersHorizontal />
                          Filters{Object.keys(filters).length ? " •" : ""}
                        </button>
                      </div>
                    </div>
                    {(query || cuisine || Object.keys(filters).length > 0) && (
                      <button
                        className="link clear"
                        onClick={() => {
                          Q("");
                          I("");
                          G({});
                        }}
                      >
                        Clear filters {query} <X />
                      </button>
                    )}
                    {catalogStatus === "slow" && (
                      <p role="status">Still loading restaurants in {city}…</p>
                    )}
                    {catalogStatus === "retrying" && (
                      <p role="status">Reconnecting to load restaurants…</p>
                    )}
                    {catalogStatus === "failed" && (
                      <p role="alert">
                        Couldn’t load restaurants in {city}.{" "}
                        <button className="link" onClick={() => J((n) => n + 1)}>
                          Try again
                        </button>
                      </p>
                    )}
                    <div className="cards">
                      {rows === null
                        ? [1, 2, 3].map((n) => (
                            <div className="loading" key={n} />
                          ))
                        : list.map((r) => (
                            <article key={r.id}>
                              <button
                                className="card"
                                onClick={() => menuOpen(r)}
                              >
                                <div className="photo">
                                  <img src={images[r.id]} alt="" />
                                  <span>
                                    <Clock3 />
                                    {r.eta_minutes} min
                                  </span>
                                </div>
                                <div className="details">
                                  <div className="row">
                                    <strong>{r.name}</strong>
                                    <small>
                                      <Star />
                                      {r.rating}
                                    </small>
                                  </div>
                                  <p>
                                    {r.cuisine} · From ₹{r.min_dish_price}
                                  </p>
                                </div>
                              </button>
                              <button
                                aria-label={"Save " + r.name}
                                className="heart"
                                aria-pressed={saved.includes(r.id)}
                                onClick={() => {
                                  const next = saved.includes(r.id)
                                    ? saved.filter((x) => x !== r.id)
                                    : [...saved, r.id];
                                  S(next);
                                  notify(
                                    saved.includes(r.id)
                                      ? "Removed from saved"
                                      : "Restaurant saved",
                                  );
                                  localStorage.setItem(
                                    key,
                                    JSON.stringify(next),
                                  );
                                }}
                              >
                                <Heart />
                              </button>
                            </article>
                          ))}
                    </div>
                    {rows && !catalogStatus && !list.length && (
                      <p>
                        {tab === "Saved"
                          ? "Tap a heart to save restaurants on this device."
                          : "No matching restaurants. Try changing your filters or city."}
                      </p>
                    )}
                  </>
                ) : (
                  <>
                    <h2>Your orders</h2>
                    <button
                      className="soft usual"
                      onClick={() => ask("my usual")}
                    >
                      Find my usual <Sparkles />
                    </button>
                    {orders.length > 0 && (
                      <button
                        className="soft usual"
                        onClick={() => ask("my favourites")}
                      >
                        Frequently ordered <Sparkles />
                      </button>
                    )}
                    {!orders.length && <p>No orders yet.</p>}
                    {orders.map((o) => (
                      <button
                        className="order row"
                        key={o.order_id}
                        onClick={() =>
                          run(async () => {
                            A(await api("orders/" + o.order_id + "/track"));
                            M("Track order");
                          })
                        }
                      >
                        <span className="orderIcon">
                          <ReceiptText />
                        </span>
                        <span className="grow">
                          Order #{o.order_id.slice(0, 6).toUpperCase()}
                          <p>
                            {new Date(o.created_at).toLocaleString("en-IN")}
                          </p>
                        </span>
                        ₹{o.total_amount} <ChevronRight />
                      </button>
                    ))}
                  </>
                )}
              </>
            )}{" "}
          </div>
          <aside>
            {bag}
            {activeStatus}
            <section className="settings">
              <div className="row">
                <h3>
                  <SlidersHorizontal /> Food preferences
                </h3>
                <button
                  className="link"
                  onClick={() => (user ? profile() : auth(null))}
                >
                  Edit
                </button>
              </div>
              {user ? (
                <>
                  <p>
                    <Leaf />
                    {diets[user.diet]}
                  </p>
                  <p>
                    <Wallet />₹{user.default_budget} budget
                  </p>
                  <p>
                    <ShieldCheck />
                    {user.allergens.join(", ") || "No exclusions"}
                  </p>
                </>
              ) : (
                <>
                  <p>
                    Set your diet, allergies and budget for better suggestions.
                  </p>
                  <button
                    className="soft"
                    onClick={() => {
                      auth(null);
                      L("Try demo");
                    }}
                  >
                    Try a demo <ArrowRight />
                  </button>
                </>
              )}
            </section>
            <button className="genie" onClick={() => show("Ask Genie")}>
              <Sparkles />
              Ask Genie <ChevronRight />
            </button>
          </aside>
        </div>
      </main>
      {panel && (
        <dialog
          className={panel === "Ask Genie" ? "chatWindow" : ""}
          aria-label={panel}
          ref={modal}
          onCancel={(e) => {
            e.preventDefault();
            M("");
          }}
          onClick={(e) => {
            if (e.target === modal.current) M("");
          }}
        >
          <div className="dialog">
            <div className="row">
              <h2>
                {panel === "Ask Genie" && <Sparkles />}
                {panel === "Account"
                  ? "Welcome to Twiggy"
                  : panel === "Cart"
                    ? "Bag summary"
                    : panel === "Preferences" && !user
                      ? "Delivery city"
                      : panel}
              </h2>
              <button
                className="close"
                aria-label="Close"
                onClick={() => M("")}
              >
                <X />
              </button>
            </div>
            {notice}
            {panel === "Account" && <AccountTop mode={mode} />}
            {panel === "Preferences" && user && (
              <AccountTop profile={user} city={cityName} />
            )}
            {panel === "Cart" && bag}
            {panel === "Group order" && (
              <Group
                api={api}
                room={room}
                save={saveRoom}
                finish={async (imported) => {
                  saveRoom(null);
                  M("");
                  if (imported) {
                    reset();
                    await run(async () => {
                      K(await api("cart"));
                      M("Cart");
                      notify("Group picks added");
                    });
                  }
                }}
              />
            )}
            {panel === "Track order" && (
              <>
                {status}
                {tracking.items.map((i) => (
                  <p key={i.dish_id}>
                    {i.quantity} × {i.name} · ₹{i.subtotal}
                  </p>
                ))}
              </>
            )}
            {panel === "Cuisines" && (
              <div className="pills">
                {cuisines.map((c) => (
                  <button
                    key={c}
                    onClick={() => {
                      I(c);
                      M("");
                    }}
                  >
                    {c}
                  </button>
                ))}
              </div>
            )}
            {panel === "Account" && (
              <>
                <div className="pills">
                  {["Sign in", "Sign up", "Try demo"].map((m) => (
                    <button
                      key={m}
                      className={mode === m ? "active" : ""}
                      onClick={() => {
                        L(m);
                        E("");
                      }}
                    >
                      {m}
                    </button>
                  ))}
                </div>
                <form onSubmit={login}>
                  {mode === "Try demo" ? (
                    <>
                      <p>Create a fresh test profile for simulated orders.</p>
                      {fields}
                    </>
                  ) : (
                    <>
                      {mode === "Sign up" && (
                        <label>
                          Name
                          <input name="full_name" required minLength={2} />
                        </label>
                      )}
                      <label>
                        Email
                        <input type="email" name="email" required />
                      </label>
                      <label>
                        Password
                        <input
                          type="password"
                          name="password"
                          minLength={8}
                          required
                        />
                      </label>
                    </>
                  )}
                  <button disabled={busy} className="primary">
                    {mode === "Try demo" ? "Start demo" : mode}
                  </button>
                </form>
              </>
            )}
            {panel === "Preferences" && (
              <form onSubmit={save}>
                {fields}
                <button disabled={busy} className="primary">
                  Save
                </button>
                {user && (
                  <button
                    type="button"
                    className="link"
                    onClick={() =>
                      run(async () => {
                        saveRoom(null);
                        await api("auth/logout", "POST");
                        location.reload();
                      })
                    }
                  >
                    <LogOut />
                    Sign out
                  </button>
                )}
              </form>
            )}
            {panel === "Search" && (
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  Q(e.target.q.value);
                  M("");
                }}
              >
                <input
                  aria-label="Search dishes"
                  defaultValue={query}
                  placeholder="Dish or restaurant"
                  name="q"
                />
                <button className="primary">Search</button>
              </form>
            )}
            {panel === "Filters" && (
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  G(
                    Object.fromEntries(
                      [...new FormData(e.target)].filter(([, v]) => v),
                    ),
                  );
                  M("");
                }}
              >
                <label>
                  Maximum dish price (₹)
                  <input
                    type="number"
                    min="1"
                    name="max_price"
                    defaultValue={filters.max_price}
                  />
                </label>
                <label>
                  Maximum delivery time (minutes)
                  <input
                    type="number"
                    min="1"
                    name="max_eta"
                    defaultValue={filters.max_eta}
                  />
                </label>
                <label>
                  Minimum spice level
                  <input
                    type="number"
                    min="0"
                    max="5"
                    name="min_spice"
                    defaultValue={filters.min_spice}
                  />
                </label>
                <label>
                  <input
                    type="checkbox"
                    name="veg_only"
                    value="true"
                    defaultChecked={!!filters.veg_only}
                  />{" "}
                  Vegetarian only
                </label>
                <button className="primary">Apply filters</button>
              </form>
            )}
            {panel === "Ask Genie" && (
              <>
                <div className="scroll chat" aria-live="polite">
                  {!chat.length && (
                    <p>
                      Tell me what you feel like eating, in English or Hinglish.
                      I’ll show a preview before placing an order.
                    </p>
                  )}
                  {!chat.length && (
                    <div className="quick">
                      {[
                        ["Spicy picks under ₹300", "Show spicy food under 300"],
                        ["Something sweet", "Show sweet dishes"],
                        ["Picks for right now", "Suggest for now"],
                        ["My usual", "my usual"],
                        ["Frequently ordered", "my favourites"],
                      ].map(([label, msg]) => (
                        <button key={msg} onClick={() => ask(msg)}>
                          {label}
                          <ChevronRight />
                        </button>
                      ))}
                    </div>
                  )}
                  {chat.map((m, i) =>
                    m.prompt ? (
                      <div key={i} className="bubble">
                        {m.prompt}
                      </div>
                    ) : (
                      <div key={i} className="reply">
                        <Sparkles />
                        {m.tools?.length > 0 && (
                          <details>
                            <summary>{m.tools.length} steps</summary>
                            {m.tools.map((tool, j) => (
                              <p className="trace" key={j}>
                                {j + 1}. {tool.replaceAll("_", " ")}
                              </p>
                            ))}
                          </details>
                        )}
                        {m.reply || "Checking…"}
                        {m.reply && (
                          <button
                            aria-label="Read aloud"
                            onClick={() => {
                              window.speechSynthesis?.cancel();
                              window.speechSynthesis?.speak(
                                new SpeechSynthesisUtterance(
                                  m.spoken || m.reply,
                                ),
                              );
                            }}
                          >
                            <Volume2 />
                          </button>
                        )}
                      </div>
                    ),
                  )}
                  {answer.preview && (
                    <Review
                      summary={answer.summary}
                      extra={answer.extra}
                      busy={busy}
                      cart={cart}
                      ask={ask}
                    />
                  )}
                  {answer.choices?.length > 1 && (
                    <div className="compare" aria-label="Compare these dishes">
                      {["Fastest", "Cheapest", "Least spicy"].map((label) => (
                        <button
                          key={label}
                          disabled={busy}
                          onClick={() => ask(label)}
                        >
                          {label}
                        </button>
                      ))}
                    </div>
                  )}
                  {answer.choices?.map((dish, i) => (
                    <Choice
                      key={dish.id}
                      dish={dish}
                      index={i}
                      select={() => ask(String(i + 1))}
                    />
                  ))}
                  {answer.alternatives?.length > 0 && (
                    <div className="compare" aria-label="Other searches">
                      {answer.alternatives.map((label) => (
                        <button
                          key={label}
                          disabled={busy}
                          onClick={() => ask(label)}
                        >
                          {label}
                        </button>
                      ))}
                    </div>
                  )}
                  {answer.has_more && (
                    <button
                      className="link nextPicks"
                      disabled={busy}
                      onClick={() => ask("More options")}
                    >
                      More options <ChevronRight />
                    </button>
                  )}
                  {activeStatus}
                  <div ref={bottom} />
                </div>
                {composer()}
              </>
            )}
            {busy && <div className="wait">Working…</div>}
          </div>
        </dialog>
      )}
    </>
  );
}
