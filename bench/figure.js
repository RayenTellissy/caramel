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

// The README and the interactive report use the same 32-client snapshot.
function drawFigure(canvas, data, mark) {
  const width = 1000, height = 552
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

  const stacks = [
    ["Caramel", "Blood"], ["NestJS", "Express"], ["Go", "net/http"], ["Rust", "Axum"]
  ]
  const cases = [["get", "Read item"], ["post", "Single quote"], ["cart", "64-item cart"]]
  const rows = data.rows.filter(row => row.clients === 32 && stacks.some(([name]) => name === row.name))
  const max = Math.max(...rows.map(row => row.rps))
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
  label("HTTP benchmark", 303, 53, 21, paper, 500)
  label("32 concurrent clients", 965, 53, 21, orange, 600, "right")
  label("Median requests per second", 34, 99, 19, paper, 500)
  label("p99 latency in milliseconds", 965, 99, 19, muted, 400, "right")
  rect(34, 119, 932, 1, "#5c4135")
  label("Server", 34, 155, 19, muted, 500)
  cases.forEach(([, title], i) => label(title, 230 + i * 254, 155, 19, muted, 500))

  stacks.forEach(([name, adapter], index) => {
    const y = 201 + index * 75 + (index ? 14 : 0)
    const ink = index === 0 ? orange : paper
    label(name, 34, y, 24, ink, 700)
    label(adapter, 34, y + 22, 16, muted)
    cases.forEach(([key], i) => {
      const row = rows.find(row => row.case === key && row.name === name)
      const x = 230 + i * 254
      label(fmt(row.rps), x, y, 25, ink, 700)
      label(row.p99_ms.toFixed(3) + " ms", x + 228, y, 16, muted, 400, "right", mono)
      const length = 228 * row.rps / max
      ctx.fillStyle = "#432f2b"
      ctx.beginPath()
      ctx.roundRect(x, y + 10, 228, 16, 8)
      ctx.fill()
      if (index === 0) {
        caramelBar(ctx, x, y + 10, length, [16, 21, 14][i])
      } else {
        ctx.fillStyle = "#bba89e"
        ctx.beginPath()
        ctx.roundRect(x, y + 10, length, 16, 8)
        ctx.fill()
      }
    })
  })

  rect(34, 488, 932, 1, "#5c4135")
  label([data.cpu, "HTTP/1.1 loopback", data.rounds + " trials × " + data.duration + " s",
         fmt(data.errors) + " errors"].join("    ·    "), 34, 527, 18, muted, 500)
  label(data.date, 965, 527, 16, muted, 400, "right", mono)
}
