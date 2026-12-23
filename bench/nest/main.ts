import 'reflect-metadata'
import {
  Body, Controller, Get, HttpCode, Module, Param, ParseBoolPipe, ParseIntPipe,
  Post, Query, UnprocessableEntityException, UnsupportedMediaTypeException, Headers,
} from '@nestjs/common'
import { NestFactory } from '@nestjs/core'

function valid(value: number) {
  return Number.isInteger(value) && value >= 1 && value <= 1_000_000
}

@Controller('v1')
class BenchController {
  @Get('items/:id')
  item(@Param('id', new ParseIntPipe({ errorHttpStatusCode: 404 })) id: number, @Query('active', ParseBoolPipe) active: boolean) {
    return { id, active }
  }

  @Post('quotes')
  @HttpCode(200)
  quote(@Headers('content-type') type: string, @Body() input: { quantity: number, unit_price: number }) {
    if (type?.split(';')[0].trim().toLowerCase() !== 'application/json') {
      throw new UnsupportedMediaTypeException()
    }
    if (!valid(input?.quantity) || !valid(input?.unit_price)) {
      throw new UnprocessableEntityException()
    }
    return { total: input.quantity * input.unit_price }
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
