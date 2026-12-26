import { external } from "../external";
const handle = (req) => external(req, "/mcp");
export { handle as GET, handle as POST, handle as DELETE };
