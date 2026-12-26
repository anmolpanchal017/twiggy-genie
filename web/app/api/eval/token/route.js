import { external } from "../../../external";
import { POST as browserProxy } from "../../[...path]/route";

// The app needs an HttpOnly session. The published evaluator contract needs JSON.
export function POST(req) {
  if (req.headers.get("x-twiggy") === "web") {
    return browserProxy(req, {
      params: Promise.resolve({ path: ["eval", "token"] }),
    });
  }
  return external(req, "/api/eval/token");
}
