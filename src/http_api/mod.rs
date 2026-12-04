// SPDX-License-Identifier: GPL-3.0-or-later
//! Embedded HTTP REST API (axum, port 8080 by default).
//!
//! Responsibilities:
//! * build shared application state,
//! * run screen-state, rotation and fullscreen background tasks,
//! * serve the REST API and embedded Web Manager.

pub mod auth;
pub mod errors;
pub mod handlers;
pub mod manager;
pub mod models;
pub mod routes;
pub mod state;

use std::net::SocketAddr;
use std::sync::Arc;
use std::time::Duration;

use tower_http::cors::{AllowOrigin, CorsLayer};
use tracing::{error, info, warn};

pub use state::{AppState, PanelRuntimeState, WallCommand, WallState};

use crate::config::Config;
use crate::kms::{check_screen_via_kms, DisplayBackend};
use crate::wall::Resolution;
