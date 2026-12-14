"use client";

import { useCrmVisibility } from "../lib/useCrmVisibility";
import { useWorkspaceBrand } from "../lib/useWorkspaceBrand";

/**
 * The theme2exsel footer (`theme2exsel_footer()`), rendered by layout.tsx
 * under every CRM page. Four bands top to bottom: #1E293B "Back to top",
 * #0F172A info + columns + base, #0B1220 legal.
 *
 * Chrome only: no data surface lives here, so nothing carries data-surface-id.
 * The registry gate (tests/delivery_qa2/adopted-round3.test.cjs) flags every
 * <section>/<article>/<table> and any div/span whose class looks like a card,
 * panel, tile, metric or kpi — this markup uses div/nav/ul/p only, with the
 * theme's own class names, none of which match that pattern.
 *
 * Every CRM destination is gated by the SAME visibility policy as CrmChrome
 * (Codex round 7 on PR #13): a surface the administrator hid is not advertised,
 * and the gate fails closed until the policy has loaded (a link to a hidden or
 * not-yet-known surface renders as plain text).
 */

const MARKETS: readonly { code: string; name: string; note?: string }[] = [
  { code: "DE", name: "Germany" },
  { code: "FR", name: "France" },
  { code: "UK", name: "United Kingdom" },
  { code: "ES", name: "Spain" },
  { code: "IT", name: "Italy" },
  { code: "US", name: "United States" },
  { code: "NL", name: "Netherlands", note: "deferred" },
];

const PSS_HREF = "/products?sort=pss";

const TERMS: readonly { title: string; text: string; link: string }[] = [
  { title: "Demand side", text: "Will it sell? Default weights: Demand 20, Momentum 10, Viral 8.", link: "Demand, momentum and viral signals" },
  { title: "Economics", text: "Makes money? Default weights: Price and margin 20, Supply 15.", link: "Price, margin and supply" },
  { title: "Winnability", text: "Can we win it? Default weights: Competition 10, Marketing 7, Reviews 6.", link: "Competition, marketing and reviews" },
  { title: "Listing readiness", text: "Can we list it well? Default weight: Listing 4.", link: "Listing quality" },
  { title: "Confidence", text: "Coverage × freshness × model agreement.", link: "How confidence is scored" },
  { title: "Hard vetoes", text: "Restricted brand, IP, hazmat, compliance and an Amazon-dominated offer cap the score at 0 with the reason.", link: "Veto reasons" },
];

/**
 * A destination's visibility key: `surface:<key>` like the chrome, or "admin" for User access.
 * A fragment link into the control room also names its target section's key (Codex round 13):
 * the surface may be visible while that section is hidden, and then the target is not rendered.
 */
type FooterLink = { href?: string; label: string; gate?: string; section?: string };

const COLUMNS: readonly { id: string; title: string; links: readonly FooterLink[] }[] = [
  {
    id: "ft-control",
    title: "Control room",
    links: [
      { href: "/#overview", label: "Overview", gate: "surface:control-room", section: "section:control-room:overview" },
      { href: "/#products", label: "Products", gate: "surface:control-room", section: "section:control-room:products" },
      { href: "/#analytics", label: "Analytics", gate: "surface:control-room", section: "section:control-room:analytics" },
      { href: "/#country-desks", label: "Country desks", gate: "surface:control-room", section: "section:control-room:country-desks" },
    ],
  },
  {
    id: "ft-work",
    title: "Work",
    links: [
      { href: "/products", label: "Product browser", gate: "surface:products" },
      { href: "/products/selection", label: "Selection cockpit", gate: "surface:product-selection" },
      { href: "/workflows", label: "Workflows", gate: "surface:workflow-evidence" },
      { href: "/commissions", label: "Commissions", gate: "surface:commissions" },
      { href: "/passports", label: "P2P passports", gate: "surface:p2p-passports" },
    ],
  },
  {
    id: "ft-lanes",
    title: "Lanes",
    links: [
      { href: "/yousell", label: "yousell.online", gate: "surface:yousell" },
      { href: "/user-access", label: "User access", gate: "admin" },
    ],
  },
  {
    id: "ft-help",
    title: "Help",
    links: [
      { label: "Roadmap: docs/ops/PILOT_ROADMAP_2026-09-27.md" },
      { href: "https://shop.exsel.ai", label: "Storefront" },
    ],
  },
];

export default function CrmFooter() {
  const visibility = useCrmVisibility();
  const brand = useWorkspaceBrand();
  const allowed = (gate?: string) => !gate || (gate === "admin" ? visibility.admin : visibility.canSee(gate));
  const linkAllowed = (link: FooterLink) => allowed(link.gate) && (!link.section || visibility.canSee(link.section));
  const productsAllowed = visibility.canSee("surface:products");
  return (
    <footer className="ft" role="contentinfo">
      <a className="ft__top" href="#top">Back to top</a>
      <div className="ft__info">
        <div className="wrap ft__info-in">
          <div className="ft__stock">
            <h2 id="ft-markets">Markets in scope</h2>
            <ul className="ft__stock-list ft__stock-list--markets" aria-labelledby="ft-markets">
              {MARKETS.map((market) => (
                <li key={market.code}>
                  <span>
                    <span>{market.code} {market.name}</span>
                    {market.note ? <small>{market.note}</small> : null}
                  </span>
                </li>
              ))}
            </ul>
          </div>
          <div className="ft__terms" id="ft-terms">
            <h2>How the Product Strength Signal works</h2>
            <p className="ft__term-lead">
              The weights below are the code defaults. Each marketplace engine resolves its own weights from
              Engine Variables (pss_weight_&lt;sub-score&gt;_&lt;MARKET&gt;) and the product passport shows the
              stored per-market values; nothing is shared between the six engines.
            </p>
            <div className="ft__term-grid">
              {TERMS.map((term) => (
                <div className="ft__term" key={term.title}>
                  <h3>{term.title}</h3>
                  <p>{term.text}</p>
                  {productsAllowed ? <a href={PSS_HREF}>{term.link}</a> : <span>{term.link}</span>}
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
      <nav className="wrap ft__cols" aria-label="Footer">
        {COLUMNS.map((column) => (
          <div className="ft__col" key={column.id}>
            <h2 id={column.id}>{column.title}</h2>
            <ul aria-labelledby={column.id}>
              {column.links.filter((link) => linkAllowed(link)).map((link) => (
                <li key={link.label}>
                  {link.href ? <a href={link.href}>{link.label}</a> : <span>{link.label}</span>}
                </li>
              ))}
            </ul>
          </div>
        ))}
      </nav>
      <div className="ft__base">
        <div className="wrap ft__base-in">
          {visibility.canSee("surface:control-room")
            ? <a className="ft__logo" href="/">{brand.wordmark_main}<span>{brand.wordmark_accent}</span></a>
            : <span className="ft__logo">{brand.wordmark_main}<span>{brand.wordmark_accent}</span></span>}
          <span className="ft__pill">{brand.footer_label}</span>
          <span className="ft__pill">English</span>
        </div>
      </div>
      <div className="ft__legal-band">
        <div className="wrap">
          <div className="ft__prov">
            <p className="fresh" id="freshness">
              <b>Data provenance.</b> Ranked rows and the Product Strength Signal come from the engine build landed in
              app.ranked_product; every figure carries its source clock (as-of stamps). Marketplace ratings appear only where their evidence passes policy, each with its source clock.
            </p>
          </div>
          <ul className="ft__legal">
            {brand.terms_url ? <li><a href={brand.terms_url}>Terms</a></li> : null}
            {brand.privacy_url ? <li><a href={brand.privacy_url}>Privacy</a></li> : null}
            <li>{brand.footer_legal}</li>
          </ul>
        </div>
      </div>
    </footer>
  );
}
