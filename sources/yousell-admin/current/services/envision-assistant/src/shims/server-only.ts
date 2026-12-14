// Host binding for the Next.js `server-only` marker package.
// In Next it throws when imported from a client bundle; a standalone Node
// service is server-only by construction, so the binding is an empty module.
export {};
