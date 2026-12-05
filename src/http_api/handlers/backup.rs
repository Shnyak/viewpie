// SPDX-License-Identifier: GPL-3.0-or-later
//! Portable encrypted configuration backup endpoints.

use axum::{
    body::Bytes,
    extract::{DefaultBodyLimit, Json, State},
    http::{header, HeaderValue, StatusCode},
    response::{IntoResponse, Response},
    routing::post,
    Router,
};
use openssl::base64::{decode_block, encode_block};
use serde::Deserialize;

use crate::{
    config::Config,
    http_api::{errors::ApiError, state::AppState},
};

#[derive(Deserialize)]
pub struct BackupPassphrase {
    passphrase: String,
}

#[derive(Deserialize)]
pub struct BackupRestoreRequest {
    passphrase: String,
    backup_base64: String,
}

pub fn routes() -> Router<AppState> {
    Router::new()
        .route("/api/backup/export", post(export_backup))
        .route(
            "/api/backup/restore",
            post(restore_backup).layer(DefaultBodyLimit::max(24 * 1024 * 1024)),
        )
}

async fn export_backup(
    State(state): State<AppState>,
    Json(input): Json<BackupPassphrase>,
) -> Result<Response, ApiError> {
    if !(12..=1024).contains(&input.passphrase.len()) {
        return Err(ApiError::bad_request(
            "backup passphrase must contain 12-1024 bytes",
        ));
    }
    let path = state.config_path.as_str().to_string();
    let passphrase = input.passphrase;
    let backup = tokio::task::spawn_blocking(move || {
        Config::create_encrypted_backup(&path, &passphrase)
    })
    .await
    .map_err(|error| ApiError::Internal(error.to_string()))??;

    let mut response = (StatusCode::OK, Bytes::from(backup)).into_response();
    response.headers_mut().insert(
        header::CONTENT_TYPE,
        HeaderValue::from_static("application/octet-stream"),
    );
    response.headers_mut().insert(
        header::CONTENT_DISPOSITION,
        HeaderValue::from_static("attachment; filename=wallvision-backup.wvb"),
    );
    Ok(response)
}

async fn restore_backup(
    State(state): State<AppState>,
    Json(input): Json<BackupRestoreRequest>,
) -> Result<Json<serde_json::Value>, ApiError> {
    if !(12..=1024).contains(&input.passphrase.len()) {
        return Err(ApiError::bad_request(
            "backup passphrase must contain 12-1024 bytes",
        ));
    }
    if input.backup_base64.len() > 23 * 1024 * 1024 {
        return Err(ApiError::bad_request("backup file is too large"));
    }
    let backup = decode_block(&input.backup_base64)
        .map_err(|_| ApiError::bad_request("backup file is not valid base64"))?;
    let path = state.config_path.as_str().to_string();
    let passphrase = input.passphrase;
    tokio::task::spawn_blocking(move || {
        Config::restore_encrypted_backup(&path, &backup, &passphrase)
    })
    .await
    .map_err(|error| ApiError::Internal(error.to_string()))??;

    Ok(Json(serde_json::json!({"ok": true, "restart_required": true})))
}

#[allow(dead_code)]
fn encode_backup_for_json(backup: &[u8]) -> String {
    encode_block(backup)
}

#[allow(dead_code)]
fn _response_type_anchor() {
    let _ = Response::new(axum::body::Body::empty());
}
