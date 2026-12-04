// This file contains modifications generated with assistance from Qwen AI
// Original project: https://github.com/snoack/viewpie
// SPDX-License-Identifier: GPL-3.0-or-later

//! Axum route table for the REST API and embedded Web Manager.

use axum::middleware;
use axum::routing::{get, post, put};
use axum::Router;

use crate::http_api::handlers::{cameras, control, panels, restart, settings, status, update};
use crate::http_api::manager;
use crate::http_api::state::AppState;

pub fn router(state: AppState) -> Router {
    Router::new()
        // Public static shell only. The Manager's data/actions still use the
        // authenticated /api routes below.
        .route("/manager", get(manager::index))
        .route("/manager/", get(manager::index))
        .route("/manager/assets/app.js", get(manager::app_js))
        .route("/manager/assets/app.css", get(manager::app_css))
        // State control
        .route("/api/pause", post(control::pause))
        .route("/api/resume", post(control::resume))
        .route("/api/grid", post(control::grid))
        .route("/api/fullscreen", post(control::fullscreen))
        .route("/api/reload", post(control::reload))
        // TV source control
        .route("/api/tv/show", post(control::cec_show))
        .route("/api/tv/return", post(control::cec_return))
        // Display settings
        .route(
            "/api/settings",
            get(settings::get_settings).put(settings::put_settings),
        )
        // Panels
        .route(
            "/api/panels",
            get(panels::list_panels).post(panels::create_panel),
        )
        .route("/api/panels/active", get(panels::active_panel))
        .route("/api/panels/order", put(panels::reorder_panels))
        .route(
            "/api/panels/:id",
            get(panels::get_panel)
                .put(panels::update_panel)
                .delete(panels::delete_panel),
        )
        .route("/api/panels/:id/activate", post(panels::activate_panel))
        // Cameras
        .route(
            "/api/cameras",
            get(cameras::list_cameras).post(cameras::create_camera),
        )
        .route(
            "/api/cameras/:name",
            put(cameras::update_camera).delete(cameras::delete_camera),
        )
        .route("/api/cameras/:name/test", post(cameras::test_camera))
        .route("/api/cameras/:name/snapshot", get(cameras::snapshot_camera))
        // Status
        .route("/api/status", get(status::status))
        .route("/api/restart", post(restart::restart))
        .route("/api/update/check", get(update::check))
        .route("/api/update/status", get(update::update_status))
        .route("/api/update/install", post(update::install))
        .layer(middleware::from_fn(
            crate::http_api::auth::require_api_token,
        ))
        .with_state(state)
}
