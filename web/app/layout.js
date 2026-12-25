import "@fontsource-variable/dm-sans";
import "@fontsource-variable/fraunces";
import "@fontsource-variable/fraunces/full-italic.css";
import "./styles.css";
export const metadata = {
  title: "Twiggy Genie • Food delivery",
  description: "Discover nearby restaurants and order with Genie.",
};
export default function Layout({ children }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
