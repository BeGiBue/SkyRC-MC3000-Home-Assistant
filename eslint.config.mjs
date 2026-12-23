// Finds real mistakes in card and panel (duplicate keys, missing break, typos in
// names). Development tool only, no style rules, not part of the release.
const browser = Object.fromEntries((
  "window document navigator location customElements HTMLElement CustomEvent Event URL Blob fetch console performance " +
  "setTimeout clearTimeout setInterval clearInterval requestAnimationFrame cancelAnimationFrame getComputedStyle " +
  "DOMPoint ResizeObserver IntersectionObserver MutationObserver Node localStorage sessionStorage structuredClone " +
  "innerWidth innerHeight matchMedia history alert atob btoa TextDecoder TextEncoder AbortController CSS"
).split(" ").map((name) => [name, "readonly"]));

export default [{
  files: ["custom_components/skyrc_mc3000/frontend/mc3000-{card,panel,i18n}.js"],
  languageOptions: { ecmaVersion: 2024, sourceType: "module", globals: browser },
  rules: {
    "constructor-super": "error", "for-direction": "error", "getter-return": "error", "no-async-promise-executor": "error",
    "no-class-assign": "error", "no-compare-neg-zero": "error", "no-const-assign": "error", "no-constant-condition": "error",
    "no-debugger": "error", "no-dupe-args": "error", "no-dupe-class-members": "error", "no-dupe-else-if": "error",
    "no-dupe-keys": "error", "no-duplicate-case": "error", "no-fallthrough": "error", "no-func-assign": "error",
    "no-import-assign": "error", "no-invalid-regexp": "error", "no-obj-calls": "error", "no-redeclare": "error",
    "no-self-assign": "error", "no-shadow-restricted-names": "error", "no-this-before-super": "error", "no-undef": "error",
    "no-unreachable": "error", "no-unsafe-finally": "error", "no-unsafe-negation": "error",
    "no-unused-vars": ["error", { args: "none", caughtErrors: "none" }], "use-isnan": "error", "valid-typeof": "error",
  },
}];
