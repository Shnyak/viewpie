// SPDX-License-Identifier: GPL-3.0-or-later
//! Public static shell for the authenticated, same-origin Web Manager.
//! The page itself contains no credentials; API calls remain Bearer-token protected.

use axum::http::{header, HeaderValue};
use axum::response::{Html, IntoResponse, Response};

pub async fn index() -> Response {
    let mut response = Html(include_str!("../../web/manager/index.html")).into_response();
    let headers = response.headers_mut();
    headers.insert(
        header::CONTENT_SECURITY_POLICY,
        HeaderValue::from_static(
            "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'",
        ),
    );
    headers.insert(
        header::X_CONTENT_TYPE_OPTIONS,
        HeaderValue::from_static("nosniff"),
    );
    headers.insert(
        header::REFERRER_POLICY,
        HeaderValue::from_static("no-referrer"),
    );
    response
}

pub async fn app_js() -> impl IntoResponse {
    ([(header::CONTENT_TYPE, "text/javascript; charset=utf-8")],
     include_str!("../../web/manager/app.js"))
}

pub async fn app_css() -> impl IntoResponse {
    ([(header::CONTENT_TYPE, "text/css; charset=utf-8")],
     include_str!("../../web/manager/app.css"))
}
