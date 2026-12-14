"use client";

import type { ReactNode } from "react";

import LogoutButton from "./LogoutButton";
import { crmVisibilityKeyForSection } from "../lib/crmVisibility";
import { useCrmVisibility } from "../lib/useCrmVisibility";
import { useWorkspaceBrand } from "../lib/useWorkspaceBrand";

/**
 * The single chrome for every CRM surface.
 *
 * The anatomy is theme2exsel's header (the WordPress theme behind
 * shop.exsel.ai), reproduced exactly:
 *   belt   `.hd` #0F172A, 60px — wordmark, workspace readout, search, actions
 *   strip  `.hd__nav` #1E293B, 44px — "All" + the destinations + "Trade account"
 * See app/styles.css (CHROME) and the design spec's section 2.
 *
 * Under the strip, a white `.ff-toolbar` row (from the Codex redesign branch)
 * carries the page's own section anchors and its action buttons, so the belt
 * stays the exact theme belt.
 *
 * The old CRM class names (.ff-belt, .ff-belt__inner, .ff-nav, .ff-nav__inner,
 * .ff-nav__lane, .is-current) ride along on the same elements because tests
 * and scripts query them.
 *
 * DESTINATIONS is deliberately the ONLY place a CRM page is listed. Adding a
 * page here is what makes it reachable — the /commissions orphan existed
 * precisely because there was no such single list to be missing from.
 */

export type CrmSurface = "control-room" | "products" | "product-selection" | "workflow-evidence" | "execution-ladder" | "yousell" | "commissions" | "p2p-passports" | "user-access" | "digest" | "my-updates" | "reorder" | "control-centre" | "customer-search";

type Destination = { key: CrmSurface; href: string; label: string; lane?: boolean };

const DESTINATIONS: readonly Destination[] = [
  { key: "control-room", href: "/", label: "Control room" },
  { key: "products", href: "/products", label: "Product browser" },
  { key: "product-selection", href: "/products/selection", label: "Selection cockpit" },
  { key: "workflow-evidence", href: "/workflows", label: "Workflows" },
  { key: "execution-ladder", href: "/ladder", label: "Execution Ladder" },
  { key: "commissions", href: "/commissions", label: "Commissions" },
  { key: "p2p-passports", href: "/passports", label: "P2P passports" },
  // 2026-10-18: "digest" has no visibility item, so canSee("surface:digest") is admin-only.
  { key: "digest", href: "/digest", label: "Daily digest" },
  { key: "my-updates", href: "/my-updates", label: "My updates" },
  { key: "reorder", href: "/reorder", label: "Reorder" },
  // 2026-10-19 (card LINKED-APP-CONTROL-CENTRE-20261019): no visibility item either, so admin-only.
  { key: "control-centre", href: "/control-centre", label: "Spine: control centre" },
  // 2026-11-01 (founder ruling): the portal's customer search, native; no visibility item, so admin-only.
  { key: "customer-search", href: "/customer-search", label: "Customer search" },
  { key: "yousell", href: "/yousell", label: "yousell.online", lane: true },
  { key: "user-access", href: "/user-access", label: "User access" },
];

/** Markets in scope (CLAUDE.md): the header search scopes /products by these codes. */
const SEARCH_MARKETS: readonly { code: string; label: string }[] = [
  { code: "", label: "All markets" },
  { code: "DE", label: "DE" },
  { code: "FR", label: "FR" },
  { code: "UK", label: "UK" },
  { code: "ES", label: "ES" },
  { code: "IT", label: "IT" },
  { code: "US", label: "US" },
];

export type ChromeSection = { href: string; label: string };

type CrmChromeProps = {
  /** Which destination is current — rendered with aria-current and a marker. */
  active: CrmSurface;
  /** Small labelled readout in the belt (e.g. the reporting period). */
  slot?: { label: string; value: string };
  /** Page-specific buttons placed before the logout control. */
  actions?: ReactNode;
  /** In-page anchors for long surfaces; shown before the cross-page links. */
  sections?: readonly ChromeSection[];
  /** Hide sign-out when the page has already proven the user has no valid CRM session. */
  showLogout?: boolean;
};

/* Inline icons, exactly as the theme draws them: 24-box, stroke currentColor,
   width 2, round caps and joins. */
const ICON = { fill: "none", stroke: "currentColor", strokeWidth: 2, strokeLinecap: "round", strokeLinejoin: "round" } as const;

function PinIcon() {
  return (
    <svg className="hd__pin" viewBox="0 0 24 24" aria-hidden="true" {...ICON}>
      <path d="M12 21s-6-5.6-6-11a6 6 0 0 1 12 0c0 5.4-6 11-6 11z" />
      <circle cx="12" cy="10" r="2.2" />
    </svg>
  );
}
function SearchIcon() {
  return (
    <svg className="hd__ico" viewBox="0 0 24 24" aria-hidden="true" {...ICON}>
      <circle cx="11" cy="11" r="7" />
      <path d="M20 20l-3.5-3.5" />
    </svg>
  );
}
function UserIcon() {
  return (
    <svg className="hd__ico" viewBox="0 0 24 24" aria-hidden="true" {...ICON}>
      <circle cx="12" cy="8" r="4" />
      <path d="M4 21c1.2-4 4.3-6 8-6s6.8 2 8 6" />
    </svg>
  );
}
function ListIcon() {
  return (
    <svg className="hd__ico" viewBox="0 0 24 24" aria-hidden="true" {...ICON}>
      <rect x="5" y="4" width="14" height="17" rx="2" />
      <path d="M9 4.5h6M9 10h6M9 14h6M9 18h3" />
    </svg>
  );
}
function MenuIcon() {
  return (
    <svg className="hd__ico" viewBox="0 0 24 24" aria-hidden="true" {...ICON}>
      <path d="M4 7h16M4 12h16M4 17h16" />
    </svg>
  );
}

/** Belt search → /products?q=<term>&market=<XX>&sort=pss (market omitted when empty). */
function SearchForm() {
  return (
    <form
      className="hd__search"
      role="search"
      action="/products"
      method="get"
      onSubmit={(event) => {
        const form = event.currentTarget;
        const market = form.elements.namedItem("market") as HTMLSelectElement | null;
        // A blank market must not reach the URL as `market=`; disable the control
        // for the native GET submission so the browser leaves it out.
        if (market && market.value === "") market.disabled = true;
      }}
    >
      <label className="vh" htmlFor="hd-cat">Search in market</label>
      <select className="hd__cat" id="hd-cat" name="market" defaultValue="">
        {SEARCH_MARKETS.map((market) => (
          <option key={market.code || "all"} value={market.code}>{market.label}</option>
        ))}
      </select>
      <input type="search" name="q" placeholder="Search products, ASIN, EAN, brand" aria-label="Search products, ASIN, EAN, brand" />
      <input type="hidden" name="sort" value="pss" />
      <button type="submit" aria-label="Search"><SearchIcon /></button>
    </form>
  );
}

export default function CrmChrome({ active, slot, actions, sections, showLogout = true }: CrmChromeProps) {
  const visibility = useCrmVisibility();
  const brand = useWorkspaceBrand();
  const visibleSections = sections?.filter((section) =>
    visibility.canSee(crmVisibilityKeyForSection(active, section.href)),
  );
  const visibleDestinations = DESTINATIONS.filter((destination) =>
    destination.key === "user-access" ? visibility.admin : visibility.canSee(`surface:${destination.key}`),
  );
  // Every belt and strip shortcut is gated exactly like the destinations it points at
  // (Codex round 8 on PR #13): a hidden surface is never advertised, and the gate fails
  // closed until the policy has loaded, so a shortcut renders as plain text until then.
  const can = {
    home: visibility.canSee("surface:control-room"),
    products: visibility.canSee("surface:products"),
    selection: visibility.canSee("surface:product-selection"),
    workflows: visibility.canSee("surface:workflow-evidence"),
    admin: visibility.admin,
  };

  return (
    <header className="hd ff-belt" id="top" role="banner">
      <div className="wrap hd__belt ff-belt__inner">
        {can.home
          ? <a className="hd__logo" href="/">{brand.wordmark_main}<span>{brand.wordmark_accent}</span></a>
          : <span className="hd__logo">{brand.wordmark_main}<span>{brand.wordmark_accent}</span></span>}
        <p className="hd__loc">
          <PinIcon />
          <span><small>Workspace</small><b>{brand.header_label}</b></span>
        </p>
        {slot ? (
          <p className="hd__loc hd__loc--slot">
            <span><small>{slot.label}</small><b>{slot.value}</b></span>
          </p>
        ) : null}
        {can.products ? <SearchForm /> : null}
        {can.admin ? (
          <a className="hd__act hd__act--acct" href="/user-access">
            <UserIcon />
            <span className="hd__txt"><small>Hello</small><b>Account &amp; access</b></span>
          </a>
        ) : null}
        {can.workflows ? (
          <a className="hd__act hd__act--orders" href="/workflows">
            <span className="hd__txt"><small>Workflows</small><b>&amp; runs</b></span>
          </a>
        ) : null}
        {can.selection ? (
          <a className="hd__act hd__act--quote" href="/products/selection">
            <ListIcon />
            <span className="hd__txt"><small>Your</small><b><span className="hd__lbl">Selection list</span></b></span>
          </a>
        ) : null}
        {showLogout && visibility.status === "ready" ? (
          <div className="hd__acts">
            <LogoutButton />
          </div>
        ) : null}
      </div>

      <nav className="hd__nav ff-nav" aria-label="Departments">
        <div className="wrap hd__nav-inner ff-nav__inner">
          {can.home
            ? <a className="hd__all" href="/"><MenuIcon /><b>All</b></a>
            : <span className="hd__all"><MenuIcon /><b>All</b></span>}
          {visibleDestinations.map((destination) => (
            <a
              key={destination.key}
              href={destination.href}
              className={[
                destination.lane ? "ff-nav__lane" : "",
                destination.key === active ? "is-current" : "",
              ]
                .filter(Boolean)
                .join(" ") || undefined}
              aria-current={destination.key === active ? "page" : undefined}
            >
              {destination.label}
            </a>
          ))}
          {can.admin ? <a className="hd__trade" href="/user-access">Trade account</a> : null}
        </div>
      </nav>

      {actions || visibleSections?.length ? (
        <div className="ff-toolbar">
          <div className="wrap ff-toolbar__inner">
            {visibleSections?.length ? (
              <nav className="ff-toolbar__sections" aria-label="On this page">
                <span>On this page</span>
                {visibleSections.map((section) => (
                  <a key={section.href} href={section.href}>
                    {section.label}
                  </a>
                ))}
              </nav>
            ) : null}
            {actions ? <div className="ff-toolbar__actions">{actions}</div> : null}
          </div>
        </div>
      ) : null}
    </header>
  );
}
