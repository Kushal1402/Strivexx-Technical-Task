"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/utils";
import { useAuthStore } from "@/stores/auth-store";

const LINKS = [
  { href: "/dashboard", label: "Dashboard" },
  { href: "/profile", label: "Profile" },
  { href: "/settings/sessions", label: "Sessions" },
];
const ADMIN_LINK = { href: "/admin/users", label: "Admin" };

// The protected area's navigation. The Admin link is only a convenience for admins: the admin
// page checks the role again and the API enforces it (B2).
export function MainNav() {
  const pathname = usePathname();
  const isAdmin = useAuthStore((state) => state.user?.role === "admin");
  const links = isAdmin ? [...LINKS, ADMIN_LINK] : LINKS;

  return (
    <nav aria-label="Main">
      <ul className="flex flex-wrap gap-1">
        {links.map(({ href, label }) => {
          const active = pathname === href || pathname.startsWith(`${href}/`);
          return (
            <li key={href}>
              <Link
                href={href}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "rounded-md px-3 py-1.5 text-sm",
                  active
                    ? "bg-muted font-medium text-foreground"
                    : "text-muted-foreground hover:text-foreground",
                )}
              >
                {label}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
