import type { Config } from "tailwindcss";
const config: Config = { content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"], theme: { extend: { colors: { ink: "#17212b", mint: "#1DAA84" }, boxShadow: { card: "0 10px 35px rgba(30, 45, 62, .07)" } } }, plugins: [] };
export default config;
