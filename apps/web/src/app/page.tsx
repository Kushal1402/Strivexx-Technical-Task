import { redirect } from "next/navigation";

// "/" has no content of its own. A logged-out visitor is then sent on to /login by proxy.ts.
export default function Home() {
  redirect("/dashboard");
}
