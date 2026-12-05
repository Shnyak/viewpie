// SPDX-License-Identifier: GPL-3.0-or-later
//! Read-only NetworkManager inventory for the Web Manager.
//! Mutating network configuration is deliberately implemented separately.
use std::{process::Stdio, time::Duration};

use axum::Json;
use serde::Serialize;
use tokio::{process::Command, time::timeout};

use crate::http_api::errors::ApiError;

const COMMAND_TIMEOUT: Duration = Duration::from_secs(4);
const SCAN_TIMEOUT: Duration = Duration::from_secs(10);
const OUTPUT_LIMIT: usize = 64 * 1024;

#[derive(Debug, Serialize)]
pub struct NetworkStatus {
    pub available: bool,
    pub devices: Vec<NetworkDevice>,
    pub message: Option<String>,
}

#[derive(Debug, Serialize)]
pub struct NetworkDevice {
    pub interface: String,
    pub kind: String,
    pub state: String,
    pub connection: Option<String>,
    pub ssid: Option<String>,
    pub addresses: Vec<String>,
    pub gateway: Option<String>,
}

#[derive(Debug, Serialize)]
pub struct WifiScanResponse {
    pub networks: Vec<WifiNetwork>,
}

#[derive(Debug, Serialize)]
pub struct WifiNetwork {
    pub ssid: String,
    pub bssid: String,
    pub channel: Option<String>,
    pub rate: Option<String>,
    pub signal: Option<u8>,
    pub security: Option<String>,
    pub in_use: bool,
}

/// Read current Ethernet/Wi-Fi state without changing the host network.
pub async fn status() -> Result<Json<NetworkStatus>, ApiError> {
    let output = match run_nmcli(
        &[
            "--terse",
            "--escape",
            "yes",
            "--fields",
            "DEVICE,TYPE,STATE,CONNECTION",
            "device",
            "status",
        ],
        COMMAND_TIMEOUT,
    )
    .await
    {
        Ok(output) => output,
        Err(message) if message.contains("not found") => {
            return Ok(Json(NetworkStatus {
                available: false,
                devices: Vec::new(),
                message: Some("NetworkManager (nmcli) не установлен или недоступен".into()),
            }));
        }
        Err(message) => {
            return Ok(Json(NetworkStatus {
                available: false,
                devices: Vec::new(),
                message: Some(message),
            }));
        }
    };

    let mut devices = Vec::new();
    for line in output.lines().filter(|line| !line.trim().is_empty()) {
        let fields = split_escaped(line, ':');
        if fields.len() < 4 {
            continue;
        }
        let interface = fields[0].clone();
        if interface != "eth0" && interface != "wlan0" {
            continue;
        }
        let details = run_nmcli(
            &[
                "--terse",
                "--escape",
                "yes",
                "--fields",
                "IP4.ADDRESS,IP4.GATEWAY",
                "device",
                "show",
                &interface,
            ],
            COMMAND_TIMEOUT,
        )
        .await
        .unwrap_or_default();
        let mut addresses = Vec::new();
        let mut gateway = None;
        for detail in details.lines() {
            if let Some((key, value)) = split_escaped_once(detail, ':') {
                if key.starts_with("IP4.ADDRESS") && !value.is_empty() {
                    addresses.push(value);
                } else if key == "IP4.GATEWAY" && !value.is_empty() {
                    gateway = Some(value);
                }
            }
        }
        devices.push(NetworkDevice {
            interface,
            kind: fields[1].clone(),
            state: fields[2].clone(),
            connection: nonempty(fields.get(3)),
            ssid: None,
            addresses,
            gateway,
        });
    }

    if let Ok(wifi) = run_nmcli(
        &[
            "--terse",
            "--escape",
            "yes",
            "--fields",
            "IN-USE,SSID,SIGNAL,SECURITY",
            "device",
            "wifi",
            "list",
            "--rescan",
            "no",
        ],
        COMMAND_TIMEOUT,
    )
    .await
    {
        for line in wifi.lines() {
            let fields = split_escaped(line, ':');
            if fields.len() >= 4 && fields[0] == "*" {
                if let Some(device) = devices.iter_mut().find(|item| item.interface == "wlan0") {
                    device.ssid = nonempty(fields.get(1));
                }
            }
        }
    }

    // Always report both expected Raspberry Pi interfaces, including missing hardware.
    for (interface, kind) in [("eth0", "ethernet"), ("wlan0", "wifi")] {
        if !devices.iter().any(|device| device.interface == interface) {
            devices.push(NetworkDevice {
                interface: interface.into(),
                kind: kind.into(),
                state: "не обнаружен".into(),
                connection: None,
                ssid: None,
                addresses: Vec::new(),
                gateway: None,
            });
        }
    }
    devices.sort_by(|left, right| left.interface.cmp(&right.interface));

    Ok(Json(NetworkStatus {
        available: true,
        devices,
        message: None,
    }))
}

/// Trigger a bounded, on-demand Wi-Fi scan. No connection or profile is changed.
pub async fn scan_wifi() -> Result<Json<WifiScanResponse>, ApiError> {
    let output = run_nmcli(
        &[
            "--terse",
            "--escape",
            "yes",
            "--fields",
            "IN-USE,SSID,BSSID,CHAN,RATE,SIGNAL,SECURITY",
            "device",
            "wifi",
            "list",
            "--rescan",
            "yes",
        ],
        SCAN_TIMEOUT,
    )
    .await
    .map_err(ApiError::Unavailable)?;
    let mut networks = Vec::new();
    for line in output.lines().filter(|line| !line.trim().is_empty()) {
        let fields = split_escaped(line, ':');
        if fields.len() < 7 || fields[1].is_empty() {
            continue;
        }
        let signal = fields[5].parse::<u8>().ok().filter(|value| *value <= 100);
        networks.push(WifiNetwork {
            ssid: fields[1].clone(),
            bssid: fields[2].clone(),
            channel: nonempty(fields.get(3)),
            rate: nonempty(fields.get(4)),
            signal,
            security: nonempty(fields.get(6)),
            in_use: fields[0] == "*",
        });
    }
    networks.sort_by(|left, right| {
        right
            .signal
            .unwrap_or(0)
            .cmp(&left.signal.unwrap_or(0))
            .then_with(|| left.ssid.cmp(&right.ssid))
    });
    networks.dedup_by(|left, right| left.bssid == right.bssid);
    networks.truncate(128);
    Ok(Json(WifiScanResponse { networks }))
}

async fn run_nmcli(args: &[&str], limit: Duration) -> Result<String, String> {
    let mut command = Command::new("nmcli");
    command
        .args(args)
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::null())
        .kill_on_drop(true);
    let output = timeout(limit, command.output())
        .await
        .map_err(|_| "NetworkManager запрос превысил время ожидания".to_string())?
        .map_err(|error| {
            if error.kind() == std::io::ErrorKind::NotFound {
                "nmcli not found".to_string()
            } else {
                "не удалось выполнить запрос NetworkManager".to_string()
            }
        })?;
    if output.stdout.len() > OUTPUT_LIMIT {
        return Err("NetworkManager вернул слишком большой ответ".into());
    }
    if !output.status.success() {
        return Err("NetworkManager отклонил запрос состояния сети".into());
    }
    String::from_utf8(output.stdout)
        .map_err(|_| "NetworkManager вернул некорректный текстовый ответ".into())
}

fn split_escaped(value: &str, delimiter: char) -> Vec<String> {
    let mut fields = Vec::new();
    let mut current = String::new();
    let mut escaped = false;
    for character in value.chars() {
        if escaped {
            current.push(character);
            escaped = false;
        } else if character == '\\' {
            escaped = true;
        } else if character == delimiter {
            fields.push(std::mem::take(&mut current));
        } else {
            current.push(character);
        }
    }
    if escaped {
        current.push('\\');
    }
    fields.push(current);
    fields
}

fn split_escaped_once(value: &str, delimiter: char) -> Option<(String, String)> {
    let mut escaped = false;
    for (index, character) in value.char_indices() {
        if escaped {
            escaped = false;
        } else if character == '\\' {
            escaped = true;
        } else if character == delimiter {
            let left = split_escaped(&value[..index], delimiter)
                .into_iter()
                .next()?;
            let right = split_escaped(&value[index + character.len_utf8()..], delimiter)
                .into_iter()
                .next()?;
            return Some((left, right));
        }
    }
    None
}

fn nonempty(value: Option<&String>) -> Option<String> {
    value
        .filter(|value| !value.is_empty() && *value != "--")
        .cloned()
}

#[cfg(test)]
mod tests {
    use super::{split_escaped, split_escaped_once};

    #[test]
    fn nmcli_escaped_fields_preserve_colons_and_backslashes() {
        assert_eq!(
            split_escaped(r"wlan0:wifi:connected:Office\: North", ':'),
            vec!["wlan0", "wifi", "connected", "Office: North"]
        );
        assert_eq!(
            split_escaped(r"wlan0:wifi:connected:Lab\\AP", ':'),
            vec!["wlan0", "wifi", "connected", "Lab\\AP"]
        );
    }

    #[test]
    fn nmcli_key_value_parser_splits_only_the_first_unescaped_colon() {
        assert_eq!(
            split_escaped_once(r"IP4.ADDRESS[1]:192.168.1.20/24", ':'),
            Some(("IP4.ADDRESS[1]".into(), "192.168.1.20/24".into()))
        );
        assert_eq!(
            split_escaped_once(r"GENERAL.CONNECTION:Office\: North", ':'),
            Some(("GENERAL.CONNECTION".into(), "Office: North".into()))
        );
    }
}
