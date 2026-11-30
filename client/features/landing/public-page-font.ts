import localFont from "next/font/local"

export const publicPageFont = localFont({
  src: "../../node_modules/@fontsource-variable/lora/files/lora-latin-wght-normal.woff2",
  weight: "400 700",
  variable: "--font-public-heading",
  display: "swap",
})
