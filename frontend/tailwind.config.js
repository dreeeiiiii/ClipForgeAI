export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: { extend: { colors: {
    background: "var(--background)", foreground: "var(--foreground)",
    surface: "var(--surface-1)", border: "var(--border)",
    primary: "var(--primary)", muted: "var(--muted-foreground)",
  }, borderRadius: { lg: "var(--radius)" } } }, plugins: [],
};
