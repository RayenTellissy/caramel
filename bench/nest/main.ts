import 'reflect-metadata'
import {
  Body, Controller, Get, HttpCode, Module, Param, ParseBoolPipe, ParseIntPipe,
  Post, Query, UnprocessableEntityException, UnsupportedMediaTypeException, Headers,
} from '@nestjs/common'
import { NestFactory } from '@nestjs/core'

function valid(value: number) {
  return Number.isInteger(value) && value >= 1 && value <= 1_000_000
}

type Order = { quantity: number, unit_price: number }

function subtotal(item: Order) {
  if (!valid(item?.quantity) || !valid(item?.unit_price)) {
    throw new UnprocessableEntityException()
  }
  return item.quantity * item.unit_price
}

function requireJson(type: string) {
  if (type?.split(';')[0].trim().toLowerCase() !== 'application/json') {
    throw new UnsupportedMediaTypeException()
  }
}

@Controller('v1')
class BenchController {
  @Get('items/:id')
  item(@Param('id', new ParseIntPipe({ errorHttpStatusCode: 404 })) id: number, @Query('active', ParseBoolPipe) active: boolean) {
    return { id, active }
  }

  @Get('catalog/:start')
  catalog(@Param('start', ParseIntPipe) start: number) {
    if (start < 0 || start > 1_000_000) throw new UnprocessableEntityException()
    const items = new Array(10_000)
    for (let i = 0; i < items.length; i++) {
      const id = start + i
      items[i] = { id, active: id % 2 === 0 }
    }
    return items
  }

  @Post('quotes')
  @HttpCode(200)
  quote(@Headers('content-type') type: string, @Body() input: Order) {
    requireJson(type)
    return { total: subtotal(input) }
  }

  @Post('carts')
  @HttpCode(200)
  cart(@Headers('content-type') type: string, @Body() input: { items: Order[] }) {
    requireJson(type)
    if (!Array.isArray(input?.items) || !input.items.length) {
      throw new UnprocessableEntityException()
    }
    let total = 0
    for (const item of input.items) total += subtotal(item)
    return { total }
  }
}

@Module({ controllers: [BenchController] })
class BenchModule {}

async function main() {
  const app = await NestFactory.create(BenchModule, { logger: false, bodyParser: false })
  const express = app.getHttpAdapter().getInstance()
  express.disable('etag')
  app.use(require('express').json({ limit: 4096 }))
  const server = await app.listen(Number(process.env.PORT ?? 0), '127.0.0.1')
  console.error(`Listening on http://127.0.0.1:${server.address().port}`)
}

void main()
