"use client";
import { useState, useEffect } from "react";
import { motion, MotionConfig } from "framer-motion";
import {
  ArrowLeft,
  Clock3,
  Star,
  MapPin,
  Plus,
  X,
  ShoppingBag,
  ChefHat,
  Bike,
  House,
  ClipboardCheck,
  ChevronRight,
  ShieldCheck,
  Search,
} from "lucide-react";
const names = [
  "Aloo Paratha",
  "Bhel Puri",
  "Butter Chicken",
  "Chettinad Chicken",
  "Chicken Kathi Roll",
  "Chilli Paneer",
  "Chocolate Brownie",
  "Chole Bhature",
  "Crab Masala",
  "Dabeli",
  "Dal Makhani",
  "Egg Biryani",
  "Egg Fried Rice",
  "Fruit Custard",
  "Grilled Chicken Bowl",
  "Hyderabadi Chicken Biryani",
  "Idli Sambar",
  "Jeera Rice",
  "Kadai Paneer",
  "Kung Pao Chicken",
  "Lemon Rice",
  "Medu Vada",
  "Millet Khichdi",
  "Mutton Biryani",
  "Paneer Tikka Salad",
  "Pav Bhaji",
  "Peanut Chikki",
  "Prawn Curry",
  "Rasmalai",
  "Rava Upma",
  "Rogan Josh",
  "Schezwan Fried Rice",
  "Sprouts Chaat",
  "Vada Pav",
  "Veg Dum Biryani",
  "Veg Manchurian",
  "Mysore Masala Dosa",
  "Paneer Butter Masala",
];
const originals = [
  "Paneer Biryani",
  null,
  "Masala Dosa",
  "Veg Hakka Noodles",
  "Pani Puri",
  "Gulab Jamun",
  "Quinoa Salad",
  "Veg Thali",
  "Fish Fry",
];
export function dishPhoto(name) {
  const base = name?.split(" (")[0],
    index = names.indexOf(base),
    old = originals.indexOf(base);
  return index >= 0
    ? "/dishes/" + index + ".webp"
    : old >= 0
      ? "/food" + old + ".webp"
      : "/dishes/40.webp";
}
export function photos(list) {
  const used = new Set();
  return Object.fromEntries(
    list.map((r) => {
      const choices = r.matches.map((d) => dishPhoto(d.name));
      const chosen =
        choices.find((p) => !used.has(p)) || choices[0] || "/dishes/40.webp";
      used.add(chosen);
      return [r.id, chosen];
    }),
  );
}
export function Enter({ children, kind }) {
  return (
    <MotionConfig reducedMotion="user">
      <motion.div
        className={kind}
        initial={{ opacity: 0, y: 9 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.2 }}
      >
        {children}
      </motion.div>
    </MotionConfig>
  );
}
export function Menu({ menu, close, change, busy, user, cart }) {
  const [term, setTerm] = useState(""),
    [sort, setSort] = useState("Recommended");
  const rows = menu.dishes.filter((d) =>
    d.name.toLowerCase().includes(term.toLowerCase().trim()),
  );
  if (sort === "Price") rows.sort((a, b) => a.price - b.price);
  if (sort === "Fastest") rows.sort((a, b) => a.eta_minutes - b.eta_minutes);
  const r = menu.info;
  return (
    <Enter kind="menuPage">
      <button className="link back" aria-label="Close" onClick={close}>
        <ArrowLeft /> Back to restaurants
      </button>
      <div className="menuCover">
        <div>
          <small>
            {r.cuisine} · {r.city}
          </small>
          <h2>{r.name}</h2>
          <div className="facts">
            <span>
              <Star /> {r.rating}
            </span>
            <span>
              <Clock3 /> {r.eta_minutes} min
            </span>
            <span>
              <MapPin /> {r.distance_km} km
            </span>
          </div>
        </div>
        <img src={menu.cover} alt="" />
      </div>
      <div className="row heading">
        <h2>
          Menu <small>{rows.length} dishes</small>
        </h2>
        <select
          aria-label="Sort menu"
          value={sort}
          onChange={(e) => setSort(e.target.value)}
        >
          {["Recommended", "Price", "Fastest"].map((s) => (
            <option key={s}>{s}</option>
          ))}
        </select>
      </div>
      <div className="menuSearch">
        <Search />
        <input
          aria-label="Search this menu"
          placeholder="Search this menu"
          value={term}
          onChange={(e) => setTerm(e.target.value)}
        />
      </div>
      <p className="footnote">
        <ShieldCheck />
        {user
          ? "Your profile filters are applied. Check listed allergens before ordering."
          : "Guest menu · Sign in to apply your dietary profile."}
      </p>
      {!rows.length && <p>No matching dishes. Try a different search.</p>}
      {rows.map((d) => {
        const inCart = cart?.items.find((i) => i.dish_id === d.id);
        return (
          <div className="dish row" key={d.id}>
            <img loading="lazy" src={dishPhoto(d.name)} alt="" />
            <div className="grow">
              <strong>
                <i className={"diet " + d.veg_type} />
                {d.name}
              </strong>
              <div className="facts">
                <b>₹{d.price}</b>
                <span>
                  <Star />
                  {d.rating}
                </span>
                <span>{d.eta_minutes} min</span>
                <span>Spice {d.spice_level}/5</span>
              </div>
              <small>
                {d.allergens.length
                  ? "Contains " + d.allergens.join(", ").replaceAll("_", " ")
                  : "No listed allergens"}
                {d.jain_friendly ? " · Jain-friendly" : ""}
              </small>
            </div>
            <button
              className="soft"
              disabled={busy || !menu.is_open}
              onClick={() => change(d.id, 1, true)}
            >
              {inCart ? "Add another" : "Add"}
              <Plus />
            </button>
          </div>
        );
      })}
    </Enter>
  );
}
const stages = [
  ["PLACED", "Placed", ClipboardCheck],
  ["ACCEPTED", "Accepted", ShoppingBag],
  ["PREPARING", "Preparing", ChefHat],
  ["OUT_FOR_DELIVERY", "On the way", Bike],
  ["DELIVERED", "Delivered", House],
];
export function Progress({ data, dismiss, cancel, busy }) {
  const position = stages.findIndex((s) => s[0] === data.status);
  const [confirm, setConfirm] = useState(false);
  return (
    <section className="status" aria-live="polite">
      <div className="row">
        <small className="overline">
          ORDER • {data.order_id.slice(0, 6).toUpperCase()}
        </small>
        {dismiss && (
          <button
            className="dismiss"
            aria-label="Dismiss order"
            onClick={dismiss}
          >
            <X />
          </button>
        )}
      </div>
      <h3>{data.restaurant_name}</h3>
      <p>
        {data.status.replaceAll("_", " ")} · ₹{data.total_amount}
      </p>
      {position >= 0 && (
        <ol className="timeline">
          {stages.map(([key, label, Icon], i) => (
            <li
              key={key}
              className={i <= position ? "done" : ""}
              aria-label={label}
              title={label}
              aria-current={position === i ? "step" : undefined}
            >
              <Icon />
            </li>
          ))}
        </ol>
      )}
      <small>{data.history.at(-1)?.message}</small>
      {data.can_cancel &&
        (confirm ? (
          <div className="row">
            <button className="danger" disabled={busy} onClick={cancel}>
              Confirm cancellation
            </button>
            <button onClick={() => setConfirm(false)}>Keep order</button>
          </div>
        ) : (
          <button className="link" onClick={() => setConfirm(true)}>
            Cancel order
          </button>
        ))}
    </section>
  );
}
export function Choice({ dish, index, select }) {
  return (
    <button className="order option" onClick={select}>
      <img src={dishPhoto(dish.name)} alt="" />
      <div className="grow">
        <b>
          {index + 1}. {dish.quantity > 1 && `${dish.quantity} × `}
          {dish.name}
        </b>
        <p>
          ₹{dish.price * dish.quantity} · {dish.eta_minutes} min · Spice{" "}
          {dish.spice_level}/5
        </p>
        <small>
          {dish.ordered_times && `Ordered ${dish.ordered_times}× · `}
          {dish.allergens.length
            ? "Contains " + dish.allergens.join(", ").replaceAll("_", " ")
            : "No listed allergens"}
        </small>
      </div>
      <ChevronRight />
    </button>
  );
}
export function Review({ summary, extra, ask, busy, cart }) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(id);
  }, []);
  const seconds = Math.max(
    0,
    Math.ceil((Date.parse(summary.expires_at) - now) / 1000),
  );
  const stale = cart && cart.version !== summary.cart_version;
  return (
    <Enter kind="receipt">
      <div className="row">
        <b>{summary.restaurant_name}</b>
        <small>
          <Clock3 />
          {summary.eta_minutes} min
        </small>
      </div>
      {summary.items.map((i) => (
        <div className="row lineitem" key={i.dish_id}>
          <img src={dishPhoto(i.name)} alt="" />
          <span className="grow">
            {i.quantity} × {i.name}
          </span>
          <b>₹{i.subtotal}</b>
        </div>
      ))}
      <p>
        <MapPin /> {summary.delivery_address}
      </p>
      <div className="row total">
        <b>Total</b>
        <strong>₹{summary.total_amount}</strong>
      </div>
      {!seconds || stale ? (
        <button
          className="primary"
          disabled={busy}
          onClick={() => ask("preview")}
        >
          {stale ? "Cart changed" : "Preview expired"} · Review again
        </button>
      ) : (
        <>
          <div className="row">
            <button
              className="primary"
              disabled={busy}
              onClick={() => ask("yes")}
            >
              {extra ? "Confirm again" : "Yes, place order"}
            </button>
            <button className="soft" disabled={busy} onClick={() => ask("no")}>
              Keep cart
            </button>
          </div>
          <small>
            Preview expires in {Math.floor(seconds / 60)}:
            {String(seconds % 60).padStart(2, "0")}
          </small>
        </>
      )}
    </Enter>
  );
}
export function AccountTop({ profile, mode, city }) {
  return (
    <div className="accountTop">
      <div>
        <span className="overline">
          {profile ? "YOUR PROFILE" : "TWIGGY GENIE"}
        </span>
        <h3>
          {profile
            ? profile.full_name
            : mode === "Sign up"
              ? "Make it yours."
              : mode === "Try demo"
                ? "Try a test order."
                : "Good food awaits."}
        </h3>
        <p>
          {profile
            ? city + " · ₹" + profile.default_budget + " budget"
            : "Personalized menus, every time."}
        </p>
      </div>
      <img src="/food0.webp" alt="" />
    </div>
  );
}
