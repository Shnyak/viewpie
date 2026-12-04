// SPDX-License-Identifier: GPL-3.0-or-later
//! Shared Bearer-token authorization for the complete HTTP API.
use axum::{
    body::Body,
    http::{header::AUTHORIZATION, HeaderMap, Method, Request},
    middleware::Next,
    response::{IntoResponse, Response},
};

use crate::http_api::errors::ApiError;

pub const TOKEN_ENV: &str = "WALLVISION_RESTART_TOKEN";
pub const LEGACY_TOKEN_ENV: &str = "VIEWPIE_RESTART_TOKEN";

fn restart_token() -> Option<String> {
    std::env::var(TOKEN_ENV)
        .or_else(|_| std::env::var(LEGACY_TOKEN_ENV))
        .ok()
}

pub fn token_configured() -> bool {
    restart_token().is_some_and(|value| !value.trim().is_empty())
}

pub fn authorize(headers: &HeaderMap) -> Result<(), ApiError> {
    let expected = restart_token().unwrap_or_default();
    if expected.trim().is_empty() {
        return Err(ApiError::Unavailable(
            "API token is not configured on the WallVision service".into(),
        ));
    }
    let supplied = headers
        .get(AUTHORIZATION)
        .and_then(|value| value.to_str().ok())
        .and_then(|value| value.strip_prefix("Bearer "))
        .unwrap_or("");
    if !constant_time_eq(expected.trim().as_bytes(), supplied.as_bytes()) {
        return Err(ApiError::Unauthorized);
    }
    Ok(())
}

/// Only the static Manager shell is public. Every data/action route remains
/// under /api and must pass Bearer-token authorization.
fn is_public_manager_asset(method: &Method, path: &str) -> bool {
    method == Method::GET
        && matches!(
            path,
            "/manager"
                | "/manager/"
                | "/manager/assets/app.js"
                | "/manager/assets/app.css"
        )
}

pub async fn require_api_token(request: Request<Body>, next: Next) -> Response {
    if is_public_manager_asset(request.method(), request.uri().path()) {
        return next.run(request).await;
    }
    match authorize(request.headers()) {
        Ok(()) => next.run(request).await,
        Err(error) => error.into_response(),
    }
}

fn constant_time_eq(expected: &[u8], supplied: &[u8]) -> bool {
    let mut difference = expected.len() ^ supplied.len();
    for index in 0..expected.len().max(supplied.len()) {
        difference |=
            usize::from(*expected.get(index).unwrap_or(&0) ^ *supplied.get(index).unwrap_or(&0));
    }
    difference == 0
}

#[cfg(test)]
mod tests {
    use super::{constant_time_eq, is_public_manager_asset};
    use axum::http::Method;

    #[test]
    fn bearer_token_comparison_is_exact() {
        assert!(constant_time_eq(b"secret", b"secret"));
        assert!(!constant_time_eq(b"secret", b"secret "));
        assert!(!constant_time_eq(b"secret", b""));
        assert!(!constant_time_eq(b"secret", b"secreT"));
    }

    #[test]
    fn only_static_manager_get_routes_are_public() {
        assert!(is_public_manager_asset(&Method::GET, "/manager"));
        assert!(is_public_manager_asset(
            &Method::GET,
            "/manager/assets/app.js"
        ));
        assert!(!is_public_manager_asset(&Method::POST, "/manager"));
        assert!(!is_public_manager_asset(&Method::GET, "/api/status"));
        assert!(!is_public_manager_asset(
            &Method::GET,
            "/manager/api/config"
        ));
    }
}
