// SPDX-License-Identifier: GPL-3.0-or-later
//! Public static shell for the authenticated, same-origin Web Manager.
//! The page itself contains no credentials; API calls remain Bearer-token protected.

use axum::response::{Html, IntoResponse};

pub async fn index() -> Html<&'static str> {
    Html(include_str!("../../web/manager/index.html"))
}

pub async fn app_js() -> impl IntoResponse {
    ([(axum::http::header::CONTENT_TYPE, "text/javascript; charset=utf-8")],
     include_str!("../../web/manager/app.js"))
}

pub async fn app_css() -> impl IntoResponse {
    ([(axum::http::header::CONTENT_TYPE, "text/css; charset=utf-8")],
     include_str!("../../web/manager/app.css"))
}
