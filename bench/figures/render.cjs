const { createCanvas, GlobalFonts, loadImage } = require("@napi-rs/canvas")
const fs = require("node:fs")
const path = require("node:path")
const { drawComparison, drawFigure, drawMixed, drawCatalog, drawLatency } = require("../figure.js")

const root = path.join(__dirname, "..")
const data = JSON.parse(fs.readFileSync(0, "utf8"))
GlobalFonts.registerFromPath(path.join(__dirname,
  "node_modules/@fontsource/fraunces/files/fraunces-latin-800-normal.woff2"), "Fraunces")

async function main() {
  const mark = await loadImage(path.join(root, "../docs/brand/mark.png"))
  for (const [file, draw] of [
    ["comparison", drawComparison],
    ["results", drawFigure],
    ["mixed", drawMixed],
    ["catalog", drawCatalog],
    ["latency", drawLatency],
  ]) {
    const canvas = createCanvas(1, 1)
    draw(canvas, data, mark)
    const dest = path.join(root, file + ".png")
    const image = canvas.toBuffer("image/png")
    if (process.argv.includes("--check")) {
      if (!fs.readFileSync(dest).equals(image)) throw new Error("PNG differs from local render: " + file)
    } else {
      fs.writeFileSync(dest, image)
    }
  }
}

main().catch(error => { console.error(error); process.exitCode = 1 })
