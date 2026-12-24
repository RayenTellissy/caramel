const { createCanvas, GlobalFonts, loadImage } = require("@napi-rs/canvas")
const fs = require("node:fs")
const path = require("node:path")
const { sheet, drawFigure, drawMixed, drawCatalog, drawLatency } = require("../figure.js")

const root = path.join(__dirname, "..")
const { http, paired } = JSON.parse(fs.readFileSync(0, "utf8"))
GlobalFonts.registerFromPath(path.join(__dirname,
  "node_modules/@fontsource/fraunces/files/fraunces-latin-800-normal.woff2"), "Fraunces")

function pairedNote(data) {
  return [http.cpu, "fdb9b77 → be8d8d5", data.rounds + " paired rounds", "HTTP/1.1 loopback"].join("    ·    ")
}

function drawIndexes(canvas, data, mark) {
  const {label, bar, rect, fmt, orange, muted, paper} = sheet(
    canvas, mark, 823, "Indexed reads", "32 clients",
    "Median requests per second", "p99 latency in milliseconds", pairedNote(data), http.date)
  const rows = data.rows.filter(row => ["auth", "tasks"].includes(row.case))
  const max = Math.max(...rows.flatMap(row => [row.before.mid, row.after.mid]))
  for (const [group, title, top] of [
    ["auth", "Static credentials", 159],
    ["tasks", "Tasks · 2 matches", 513],
  ]) {
    label(title, 34, top, 20, paper, 700)
    label("Before", 255, top, 18, muted, 500)
    label("After", 553, top, 18, orange, 600)
    label("After / before", 965, top, 17, muted, 500, "right")
    rows.filter(row => row.case === group).forEach((row, i) => {
      const y = top + 42 + i * 75
      label(fmt(row.size), 34, y + 10, 23, paper, 600)
      for (const [j, stat] of [row.before, row.after].entries()) {
        const x = 255 + j * 298
        label(fmt(stat.mid), x, y, 23, j ? orange : paper, 700)
        label(stat.p99.toFixed(3) + " ms", x + 248, y, 16, muted, 400, "right")
        bar(x, y + 9, 248, stat.mid / max, j === 1, 13)
      }
      label(row.factor.toFixed(2) + "×", 965, y + 10, 22, orange, 700, "right")
    })
  }
  rect(34, 476, 932, 1, "#5c4135")
}

function drawOperations(canvas, data, mark) {
  const {label, rect, orange, muted, paper, fmt} = sheet(
    canvas, mark, 744, "Service changes", "Before and after",
    "Median results on the same machine", "Above 1× favors the new build", pairedNote(data), http.date)
  const groups = [
    ["Requests per second", "Higher is better", ["get", "catalog", "upload"], 157],
    ["Elapsed milliseconds", "Lower is better", ["delete", "activity"], 454]
  ]
  for (const [title, subtitle, keys, top] of groups) {
    label(title, 34, top, 21, paper, 700)
    label(subtitle, 267, top, 16, muted, 400)
    label("Before", 610, top, 17, muted, 500, "right")
    label("After", 781, top, 17, orange, 600, "right")
    label("Factor", 965, top, 17, muted, 500, "right")
    data.rows.filter(row => keys.includes(row.case)).forEach((row, i) => {
      const y = top + 47 + 46 * i
      const rate = row.metric === "rps"
      const format = value => rate ? fmt(value) : value.toFixed(3)
      label(row.title, 34, y, 20, paper, 500)
      label(rate ? (row.case === "get" ? "32 clients" : "1 client") :
            (row.case === "delete" ? "per delete" : "1 note"), 353, y, 16, muted)
      label(format(row.before.mid), 610, y, 20, muted, 500, "right")
      label(format(row.after.mid), 781, y, 20, paper, 600, "right")
      label(row.factor.toFixed(2) + "×", 965, y, 20, orange, 700, "right")
    })
  }
  rect(34, 419, 932, 1, "#5c4135")
}

async function main() {
  const mark = await loadImage(path.join(root, "../docs/brand/mark.png"))
  for (const [file, draw, data] of [
    ["results", drawFigure, http],
    ["mixed", drawMixed, http],
    ["catalog", drawCatalog, http],
    ["latency", drawLatency, http],
    ["scale/indexes", drawIndexes, paired],
    ["scale/operations", drawOperations, paired],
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
