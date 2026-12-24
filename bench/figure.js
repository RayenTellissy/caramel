// The right edge of the drop stays on the throughput scale.
function caramelBar(ctx, x, y, width, drip) {
  ctx.save()
  ctx.translate(x, y)
  if (width < 44) ctx.scale(width / 44, 1)
  const w = Math.max(width, 44), tip = 16 + drip
  ctx.beginPath()
  ctx.moveTo(8, 0)
  ctx.lineTo(w - 12, 0)
  ctx.bezierCurveTo(w - 4, 0, w, 2, w, 9)
  ctx.bezierCurveTo(w, 16, w - 4, tip - 13, w - 2, tip - 8)
  ctx.bezierCurveTo(w + 1, tip + 2, w - 14, tip + 3, w - 13, tip - 6)
  ctx.bezierCurveTo(w - 12, tip - 14, w - 10, 15, w - 23, 16)
  ctx.bezierCurveTo(w * .6, 14, w * .3, 17, 7, 16)
  ctx.bezierCurveTo(-2, 15, -3, 1, 8, 0)
  ctx.closePath()
  ctx.clip()

  const syrup = ctx.createLinearGradient(0, 0, 0, 16)
  for (const [stop, color] of [[0,"#ffbe56"],[.16,"#ff930e"],[.55,"#ee6402"],[.85,"#b43800"],[1,"#7e2202"]])
    syrup.addColorStop(stop, color)
  ctx.fillStyle = syrup
  ctx.fillRect(0, 0, w, tip + 1)
  const bead = ctx.createRadialGradient(w - 6, tip - 5, 0, w - 6, tip - 5, drip + 10)
  bead.addColorStop(0, "#ffbd20")
  bead.addColorStop(.28, "#ff7d00")
  bead.addColorStop(.7, "#ec5701ee")
  bead.addColorStop(1, "#fa740000")
  ctx.fillStyle = bead
  ctx.fillRect(0, 0, w, tip + 1)

  function gleam(cx, cy, rx, ry, angle, color) {
    ctx.fillStyle = color
    ctx.beginPath()
    ctx.ellipse(cx, cy, rx, ry, angle, 0, Math.PI * 2)
    ctx.fill()
  }
  gleam(w * .31, 3.1, w * .27, 1.15, -.006, "#fff6cbd4")
  gleam(w * .82, 2.8, w * .12, .9, .004, "#ffedb9ba")
  gleam(5, 4.5, 2.6, 1, -.62, "#fff8d8")
  gleam(w - 5.2, 4.6, 3, 1.1, .6, "#fff3c9")
  gleam(w - 3.5, 11.6, 1, 3.5, .15, "#ffce62")
  gleam(w - 10.1, tip - 7, 1.3, 3, .15, "#fff7cd")
  gleam(w - 6, tip - 2.6, 2.3, 1, -.38, "#fff485")
  ctx.restore()
}

function sheet(canvas, mark, height, title, caption, left, right, note, date) {
  const width = 1000
  canvas.width = width * 2
  canvas.height = height * 2
  const ctx = canvas.getContext("2d")
  ctx.scale(2, 2)
  const paper = "#ffefd6", muted = "#c9b8af", orange = "#ffb663"
  const font = '"Helvetica Neue", Arial, sans-serif'
  const mono = 'Menlo, Consolas, monospace'
  function label(value, x, y, size, color = paper, weight = 400, align = "left", face = font) {
    ctx.fillStyle = color
    ctx.font = weight + " " + size + "px " + face
    ctx.textAlign = align
    ctx.fillText(value, x, y)
  }
  function rect(x, y, w, h, color) {
    ctx.fillStyle = color
    ctx.fillRect(x, y, w, h)
  }

  const fmt = n => Math.round(n).toLocaleString("en-US")

  const background = ctx.createLinearGradient(0, 0, width, height)
  background.addColorStop(0, "#351a12")
  background.addColorStop(.38, "#1b1111")
  background.addColorStop(1, "#26181a")
  rect(0, 0, width, height, background)
  ctx.strokeStyle = "#ff974637"
  ctx.lineWidth = .8
  for (let i = 0; i < 22; i++) {
    ctx.beginPath()
    ctx.moveTo(420 + i * 6, 0)
    ctx.bezierCurveTo(560, 105 - 4 * i, 630, 6 * i - 80, 650 + i * 4, 0)
    ctx.stroke()
  }
  ctx.drawImage(mark, 29, 15, 60, 60)
  label("Caramel", 99, 58, 38, paper, 800, "left", 'Fraunces, Georgia, serif')
  rect(280, 33, 1, 25, "#876454")
  label(title, 303, 53, 21, paper, 500)
  label(caption, 965, 53, 21, orange, 600, "right")
  label(left, 34, 99, 19, paper, 500)
  label(right, 965, 99, 19, muted, 400, "right")
  rect(34, 119, 932, 1, "#5c4135")
  rect(34, height - 64, 932, 1, "#5c4135")
  label(note, 34, height - 25, 17, muted, 500)
  label(date, 965, height - 25, 16, muted, 400, "right", mono)

  function bar(x, y, width, ratio, caramel, drip = 15) {
    ctx.fillStyle = "#432f2b"
    ctx.beginPath()
    ctx.roundRect(x, y, width, 16, 8)
    ctx.fill()
    const length = width * ratio
    if (caramel) {
      caramelBar(ctx, x, y, length, drip)
    } else {
      ctx.fillStyle = "#bba89e"
      ctx.beginPath()
      ctx.roundRect(x, y, length, 16, 8)
      ctx.fill()
    }
  }
  const stacks = [
    ["Caramel", "Blood"], ["Rust", "Axum"], ["Go", "net/http"], ["NestJS", "Express"]
  ]
  return { ctx, label, bar, rect, stacks, fmt, orange, muted, paper, mono }
}

function conditions(data) {
  const trials = data.rounds === 1 ? "trial" : "trials"
  return [data.cpu, "HTTP/1.1 loopback", data.rounds + " " + trials + " × " + data.duration + " s",
          data.errors + " errors"].join("    ·    ")
}

function drawComparison(canvas, data, mark) {
  const {ctx, label, bar, stacks, fmt, orange, muted, paper} = sheet(
    canvas, mark, 552, "Mixed HTTP traffic", "32 concurrent clients",
    "60% item reads   ·   30% quotes   ·   10% carts", "Medians across " + data.rounds + " trials",
    conditions(data), data.date)
  const rows = data.rows.filter(row => row.case === "mixed" && row.clients === 32)
  const max = Math.max(...rows.map(row => row.rps))
  label("Server", 34, 158, 19, muted, 500)
  label("Requests per second", 222, 158, 19, muted, 500)
  label("p99 latency", 965, 158, 19, muted, 500, "right")
  stacks.forEach(([name, adapter], i) => {
    const row = rows.find(row => row.name === name)
    const y = 206 + i * 78
    const ink = i ? paper : orange
    label(name, 34, y, 27, ink, 700)
    label(adapter, 34, y + 22, 17, muted)
    ctx.save()
    ctx.translate(222, y - 4)
    ctx.scale(1.5, 1.5)
    bar(0, 0, 292, row.rps / max, i === 0, 16)
    ctx.restore()
    label(fmt(row.rps), 806, y + 17, 30, ink, 700, "right")
    label(row.p99_ms.toFixed(3) + " ms", 965, y + 16, 22, ink, 500, "right")
  })
}

function drawFigure(canvas, data, mark, clients = 32) {
  const {label, bar, stacks, fmt, orange, muted, paper, mono} = sheet(
    canvas, mark, 552, "HTTP benchmark", clients === 1 ? "1 client" : clients + " concurrent clients",
    "Median requests per second", "p99 latency in milliseconds", conditions(data), data.date)
  const cases = [["get", "Read item"], ["post", "Single quote"], ["cart", "64-item cart"]]
  const rows = data.rows.filter(row => row.clients === clients && cases.some(([key]) => key === row.case))
  const max = Math.max(...rows.map(row => row.rps))
  label("Server", 34, 155, 19, muted, 500)
  cases.forEach(([, title], i) => label(title, 230 + i * 254, 155, 19, muted, 500))

  stacks.forEach(([name, adapter], index) => {
    const y = 201 + index * 75 + (index ? 14 : 0)
    const special = name === "Caramel"
    const ink = special ? orange : paper
    label(name, 34, y, 24, ink, 700)
    label(adapter, 34, y + 22, 16, muted)
    cases.forEach(([key], i) => {
      const row = rows.find(row => row.case === key && row.name === name)
      const x = 230 + i * 254
      label(fmt(row.rps), x, y, 25, ink, 700)
      label(row.p99_ms.toFixed(3) + " ms", x + 228, y, 16, muted, 400, "right", mono)
      bar(x, y + 10, 228, row.rps / max, special, [16, 21, 14][i])
    })
  })
}

function drawMixed(canvas, data, mark) {
  const {ctx, label, rect, stacks, fmt, orange, muted, paper} = sheet(
    canvas, mark, 676, "Mixed traffic", "1 to 128 clients",
    "60% item reads   ·   30% quotes   ·   10% carts", "Medians by concurrent client count",
    conditions(data), data.date)
  const colors = [orange, "#b8a4ff", "#78cdce", "#f392a3"]
  const clients = [1, 8, 32, 128]
  const rows = data.rows.filter(row => row.case === "mixed")
  const series = stacks.map(([name]) => clients.map(n => rows.find(r => r.name === name && r.clients === n)))

  function panel(x, metric, title, unit) {
    const peak = Math.max(...rows.map(row => row[metric]))
    const step = metric === "rps" ? Math.ceil(peak / 40000) * 10000 : Math.ceil(peak / 2) / 2
    const px = i => x + 49 + 125 * i
    const py = value => 342 - 160 * value / (4 * step)
    label(title, x, 155, 21, paper, 700)
    label(unit, x + 431, 155, 16, muted, 400, "right")
    for (let i = 0; i <= 4; i++) {
      const tick = i * step
      label(metric === "rps" && i ? tick / 1000 + "k" : String(tick),
            x + 39, py(tick) + 5, 14, muted, 400, "right")
      rect(px(0), py(tick), 375, 1, "#513931")
    }
    clients.forEach((n, i) => label(String(n), px(i), 369, 16, muted, 500, "center"))
    series.forEach((values, s) => {
      ctx.strokeStyle = colors[s]
      ctx.lineWidth = s ? 2.5 : 4
      ctx.beginPath()
      values.forEach((row, i) => ctx.lineTo(px(i), py(row[metric])))
      ctx.stroke()
      values.forEach((row, i) => {
        ctx.fillStyle = colors[s]
        ctx.beginPath()
        ctx.arc(px(i), py(row[metric]), s ? 4 : 5, 0, Math.PI * 2)
        ctx.fill()
      })
    })
  }

  panel(34, "rps", "Throughput", "requests / second")
  panel(527, "p99_ms", "p99 latency", "milliseconds")
  rect(34, 391, 932, 1, "#5c4135")
  label("Server", 34, 426, 17, muted)
  clients.forEach((n, i) => label(n + (n === 1 ? " client" : " clients"), 343 + 207 * i, 426, 17, muted, 500, "right"))
  stacks.forEach(([name], s) => {
    const y = 465 + s * 40
    rect(34, y - 10, 15, 5, colors[s])
    label(name, 60, y, 19, colors[s], 700)
    series[s].forEach((row, i) => {
      const x = 343 + 207 * i
      label(fmt(row.rps), x - 95, y, 19, s ? paper : orange, 600, "right")
      label(row.p99_ms.toFixed(3) + " ms", x, y, 16, muted, 400, "right")
    })
  })
}

function drawCatalog(canvas, data, mark) {
  const {label, bar, rect, stacks, fmt, orange, muted, paper} = sheet(
    canvas, mark, 578, "Large JSON", "10,000 rows per request",
    "275,001 verified bytes per response", "Bars share one throughput scale",
    conditions(data), data.date)
  const rows = data.rows.filter(row => row.case === "catalog")
  const max = Math.max(...rows.map(row => row.rps))
  label("Server", 34, 170, 19, muted, 500)
  for (const [i, clients] of [1, 32].entries()) {
    const x = 215 + 394 * i
    label(clients === 1 ? "1 client" : "32 clients", x, 155, 21, paper, 700)
    label("Req/s", x, 184, 16, muted)
    label("MiB/s", x + 196, 184, 16, muted, 400, "right")
    label("p99 latency", x + 357, 184, 16, muted, 400, "right")
    stacks.forEach(([name, adapter], s) => {
      const row = rows.find(row => row.name === name && row.clients === clients)
      const y = 225 + 75 * s + (s ? 14 : 0)
      const color = s ? paper : orange
      if (!i) {
        label(name, 34, y, 23, color, 650)
        label(adapter, 34, y + 23, 16, muted)
      }
      label(fmt(row.rps), x, y, 23, color, 700)
      label(fmt(275001 * row.rps / 1048576), x + 196, y, 20, color, 500, "right")
      label(row.p99_ms.toFixed(3) + " ms", x + 357, y, 18, muted, 400, "right")
      bar(x, y + 12, 357, row.rps / max, !s)
    })
  }
  rect(590, 143, 1, 350, "#50362f")
}

function drawLatency(canvas, data, mark) {
  const {ctx, label, rect, stacks, orange, muted, paper} = sheet(
    canvas, mark, 758, "Tail latency", "Mixed traffic",
    "Milliseconds per request    ·    Lower is better", "Lines span p50 to p99.9",
    conditions(data), data.date)
  for (const [j, clients] of [32, 128].entries()) {
    const top = 159 + j * 280
    const rows = data.rows.filter(row => row.case === "mixed" && row.clients === clients)
    const limit = Math.ceil(Math.max(...rows.map(r => r.p999_ms)))
    label(clients + " clients", 34, top, 21, orange, 700)
    label("0", 208, top, 15, muted)
    label(limit + " ms", 495, top, 15, muted, 400, "right")
    const keys = ["p50_ms", "p95_ms", "p99_ms", "p999_ms"]
    const headers = ["p50", "p95", "p99", "p99.9"]
    headers.forEach((v, k) => label(v, 609 + k * 118, top, 17, muted, 500, "right"))
    stacks.forEach(([name], s) => {
      const row = rows.find(v => v.name === name)
      const y = top + 52 + s * 53
      const color = s ? paper : orange
      const x = value => 208 + 287 * value / limit
      label(name, 34, y, 20, color, 650)
      rect(208, y - 8, 287, 2, "#503932")
      rect(x(row.p50_ms), y - 9, x(row.p999_ms) - x(row.p50_ms), 4, s ? "#aa9385" : "#f37d26")
      keys.forEach((key, k) => {
        ctx.fillStyle = color
        ctx.beginPath()
        ctx.arc(x(row[key]), y - 7, k === 0 || k === 3 ? 5 : 3.2, 0, Math.PI * 2)
        ctx.fill()
        label(row[key].toFixed(3), 609 + k * 118, y, 19, color, k === 2 ? 700 : 400, "right")
      })
    })
    if (!j) rect(34, 388, 932, 1, "#5c4135")
  }
}

if (typeof module !== "undefined") module.exports = {drawComparison, drawFigure, drawMixed, drawCatalog, drawLatency}
