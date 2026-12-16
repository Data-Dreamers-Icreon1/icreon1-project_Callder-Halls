// A company's page in look B, "Command deck" (b-company, November 30, 2026): it stands on B's canvas, drawn with the
// shared parts (web/src/ui/) and its own sheet (company.css, token names only). Routed to /account and /account/:id.
import "./company.css";

import { Account } from "../../Account";

export function CompanyPage() {
  return <Account />;
}
