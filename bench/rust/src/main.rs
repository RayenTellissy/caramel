use axum::{
    extract::{rejection::PathRejection, DefaultBodyLimit, Path, Query},
    http::StatusCode,
    routing::{get, post},
    Json, Router,
};
use serde::{Deserialize, Serialize};
use std::env;
use tokio::{net::TcpListener, runtime::Builder};

#[derive(Deserialize)]
struct Filter {
    active: bool,
}

#[derive(Serialize)]
struct Item {
    id: i64,
    active: bool,
}

#[derive(Deserialize)]
struct Order {
    quantity: i64,
    unit_price: i64,
}

#[derive(Deserialize)]
struct Cart {
    items: Vec<Order>,
}

#[derive(Serialize)]
struct Quote {
    total: i64,
}

async fn item(
    path: Result<Path<i64>, PathRejection>,
    Query(filter): Query<Filter>,
) -> Result<Json<Item>, StatusCode> {
    let Path(id) = path.map_err(|_| StatusCode::NOT_FOUND)?;
    Ok(Json(Item {
        id,
        active: filter.active,
    }))
}

async fn catalog(Path(start): Path<i64>) -> Result<Json<Vec<Item>>, StatusCode> {
    if !(0..=1_000_000).contains(&start) {
        return Err(StatusCode::UNPROCESSABLE_ENTITY);
    }
    let items = (start..start + 10_000)
        .map(|id| Item {
            id,
            active: id % 2 == 0,
        })
        .collect();
    Ok(Json(items))
}

fn subtotal(order: Order) -> Result<i64, StatusCode> {
    let valid = 1..=1_000_000;
    if !valid.contains(&order.quantity) || !valid.contains(&order.unit_price) {
        return Err(StatusCode::UNPROCESSABLE_ENTITY);
    }
    Ok(order.quantity * order.unit_price)
}

async fn quote(Json(order): Json<Order>) -> Result<Json<Quote>, StatusCode> {
    Ok(Json(Quote {
        total: subtotal(order)?,
    }))
}

async fn cart(Json(input): Json<Cart>) -> Result<Json<Quote>, StatusCode> {
    if input.items.is_empty() {
        return Err(StatusCode::UNPROCESSABLE_ENTITY);
    }
    let mut total = 0;
    for order in input.items {
        total += subtotal(order)?;
    }
    Ok(Json(Quote { total }))
}

fn main() -> std::io::Result<()> {
    let mut runtime = if env::args().nth(1).as_deref() == Some("--single-thread") {
        Builder::new_current_thread()
    } else {
        Builder::new_multi_thread()
    };
    runtime.enable_all().build()?.block_on(async {
        let app = Router::new()
            .route("/v1/items/{id}", get(item))
            .route("/v1/catalog/{start}", get(catalog))
            .route("/v1/quotes", post(quote))
            .route("/v1/carts", post(cart))
            .layer(DefaultBodyLimit::max(4096));
        let port = env::var("PORT").unwrap_or_else(|_| "0".into());
        let listener = TcpListener::bind(format!("127.0.0.1:{port}")).await?;
        eprintln!("Listening on http://{}", listener.local_addr()?);
        axum::serve(listener, app).await
    })
}
