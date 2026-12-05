// SPDX-License-Identifier: GPL-3.0-or-later
//! Bounded WS-Discovery probe for ONVIF devices on the local network.
//! This does not scan arbitrary ports or attempt credentials.
use std::{
    collections::HashMap,
    net::Ipv4Addr,
    time::{Duration, Instant},
};

use axum::extract::Json;
use serde::{Deserialize, Serialize};
use tokio::{net::UdpSocket, sync::Semaphore, time::timeout_at};

use crate::http_api::errors::ApiError;

static DISCOVERY_SEMAPHORE: Semaphore = Semaphore::const_new(1);
const MULTICAST: &str = "239.255.255.250:3702";

#[derive(Debug, Deserialize)]
pub struct DiscoveryRequest {
    /// Optional IPv4 CIDR filter, e.g. 192.168.1.0/24. WS-Discovery remains
    /// multicast; the filter only limits which replies are returned.
    #[serde(default)]
    pub subnet: Option<String>,
    /// Reply collection window, clamped to 1-8 seconds.
    #[serde(default)]
    pub timeout_ms: Option<u64>,
}

#[derive(Debug, Clone, Serialize)]
pub struct OnvifDevice {
    pub host: String,
    pub xaddrs: Vec<String>,
    pub types: Option<String>,
    pub scopes: Option<String>,
}

#[derive(Debug, Serialize)]
pub struct DiscoveryResponse {
    pub devices: Vec<OnvifDevice>,
    pub elapsed_ms: u64,
    pub method: &'static str,
}

pub async fn discover_onvif(
    Json(request): Json<DiscoveryRequest>,
) -> Result<Json<DiscoveryResponse>, ApiError> {
    let _permit = DISCOVERY_SEMAPHORE
        .try_acquire()
        .map_err(|_| ApiError::Unavailable("ONVIF discovery is already running".into()))?;
    let subnet = request
        .subnet
        .as_deref()
        .map(parse_cidr)
        .transpose()
        .map_err(ApiError::bad_request)?;
    let timeout_ms = request.timeout_ms.unwrap_or(3000).clamp(1000, 8000);
    let started = Instant::now();

    let socket = UdpSocket::bind("0.0.0.0:0").await.map_err(|error| {
        ApiError::Unavailable(format!("cannot open WS-Discovery socket: {error}"))
    })?;
    socket.set_broadcast(true).map_err(|error| {
        ApiError::Unavailable(format!("cannot enable discovery broadcast: {error}"))
    })?;

    let message_id = uuid::Uuid::new_v4();
    let probe = format!(
        r#"<?xml version="1.0" encoding="UTF-8"?>
<e:Envelope xmlns:e="http://www.w3.org/2003/05/soap-envelope"
 xmlns:w="http://schemas.xmlsoap.org/ws/2004/08/addressing"
 xmlns:d="http://schemas.xmlsoap.org/ws/2005/04/discovery">
 <e:Header>
  <w:MessageID>urn:uuid:{message_id}</w:MessageID>
  <w:To>urn:schemas-xmlsoap-org:ws:2005:04:discovery</w:To>
  <w:Action>http://schemas.xmlsoap.org/ws/2005/04/discovery/Probe</w:Action>
 </e:Header>
 <e:Body><d:Probe/></e:Body>
</e:Envelope>"#
    );
    socket
        .send_to(probe.as_bytes(), MULTICAST)
        .await
        .map_err(|error| {
            ApiError::Unavailable(format!("cannot send WS-Discovery probe: {error}"))
        })?;

    let deadline = tokio::time::Instant::now() + Duration::from_millis(timeout_ms);
    let mut buffer = vec![0u8; 16 * 1024];
    let mut devices: HashMap<String, OnvifDevice> = HashMap::new();

    loop {
        let received = match timeout_at(deadline, socket.recv_from(&mut buffer)).await {
            Ok(Ok((size, _peer))) => size,
            Ok(Err(error)) => {
                return Err(ApiError::Unavailable(format!(
                    "WS-Discovery receive failed: {error}"
                )));
            }
            Err(_) => break,
        };
        let xml = String::from_utf8_lossy(&buffer[..received]);
        let xaddrs = extract_local_element(&xml, "XAddrs")
            .unwrap_or_default()
            .split_whitespace()
            .map(xml_unescape)
            .filter(|value| value.starts_with("http://") || value.starts_with("https://"))
            .collect::<Vec<_>>();
        if xaddrs.is_empty() {
            continue;
        }
        let Some(host) = xaddrs.iter().find_map(|url| url_host(url)) else {
            continue;
        };
        if subnet.is_some_and(|network| !cidr_contains(network, &host)) {
            continue;
        }
        let key = host.to_string();
        let entry = devices.entry(key.clone()).or_insert_with(|| OnvifDevice {
            host: key,
            xaddrs: Vec::new(),
            types: extract_local_element(&xml, "Types").map(|value| xml_unescape(&value)),
            scopes: extract_local_element(&xml, "Scopes").map(|value| xml_unescape(&value)),
        });
        for address in xaddrs {
            if !entry.xaddrs.contains(&address) {
                entry.xaddrs.push(address);
            }
        }
    }

    let mut devices = devices.into_values().collect::<Vec<_>>();
    devices.sort_by(|left, right| left.host.cmp(&right.host));
    Ok(Json(DiscoveryResponse {
        devices,
        elapsed_ms: started.elapsed().as_millis() as u64,
        method: "WS-Discovery multicast",
    }))
}

#[derive(Clone, Copy)]
struct Ipv4Cidr {
    network: u32,
    prefix: u8,
}

fn parse_cidr(value: &str) -> Result<Ipv4Cidr, String> {
    let (address, prefix) = value
        .split_once('/')
        .ok_or_else(|| "subnet must use CIDR notation, for example 192.168.1.0/24".to_string())?;
    let address = address
        .parse::<Ipv4Addr>()
        .map_err(|_| "subnet must be an IPv4 CIDR".to_string())?;
    let prefix = prefix
        .parse::<u8>()
        .map_err(|_| "CIDR prefix must be between 0 and 32".to_string())?;
    if prefix > 32 {
        return Err("CIDR prefix must be between 0 and 32".into());
    }
    let mask = if prefix == 0 {
        0
    } else {
        u32::MAX << (32 - prefix)
    };
    Ok(Ipv4Cidr {
        network: u32::from(address) & mask,
        prefix,
    })
}

fn cidr_contains(network: Ipv4Cidr, host: &str) -> bool {
    let Ok(address) = host.parse::<Ipv4Addr>() else {
        return false;
    };
    let mask = if network.prefix == 0 {
        0
    } else {
        u32::MAX << (32 - network.prefix)
    };
    (u32::from(address) & mask) == network.network
}

fn url_host(url: &str) -> Option<String> {
    let (_, rest) = url.split_once("://")?;
    let authority = rest.split('/').next()?;
    let authority = authority.rsplit('@').next()?;
    if let Some(bracketed) = authority.strip_prefix('[') {
        return bracketed.split(']').next().map(str::to_string);
    }
    Some(authority.split(':').next().unwrap_or_default().to_string())
        .filter(|host| !host.is_empty())
}

fn extract_local_element(xml: &str, local_name: &str) -> Option<String> {
    let marker = format!("{local_name}>");
    let marker_index = xml.find(&marker)?;
    let open = xml[..marker_index].rfind('<')?;
    let value_start = marker_index + marker.len();
    let value_end = xml[value_start..].find("</")? + value_start;
    if value_end <= open {
        return None;
    }
    Some(xml[value_start..value_end].trim().to_string())
}

fn xml_unescape(value: &str) -> String {
    value
        .replace("&amp;", "&")
        .replace("&lt;", "<")
        .replace("&gt;", ">")
        .replace("&quot;", "\"")
        .replace("&apos;", "'")
}

#[cfg(test)]
mod tests {
    use super::{cidr_contains, extract_local_element, parse_cidr, url_host, xml_unescape};

    #[test]
    fn extracts_namespace_prefixed_onvif_fields() {
        let xml = r#"<d:ProbeMatch><d:XAddrs>http://192.168.1.20/onvif/device_service</d:XAddrs><d:Types>dn:NetworkVideoTransmitter</d:Types><d:Scopes>onvif://www.onvif.org/name/Cam&amp;Gate</d:Scopes></d:ProbeMatch>"#;
        assert_eq!(
            extract_local_element(xml, "XAddrs").as_deref(),
            Some("http://192.168.1.20/onvif/device_service")
        );
        assert_eq!(
            extract_local_element(xml, "Types").as_deref(),
            Some("dn:NetworkVideoTransmitter")
        );
        assert_eq!(
            xml_unescape(extract_local_element(xml, "Scopes").as_deref().unwrap()),
            "onvif://www.onvif.org/name/Cam&Gate"
        );
    }

    #[test]
    fn extracts_device_host_and_filters_cidr() {
        assert_eq!(
            url_host("http://192.168.1.20:8080/onvif/device_service").as_deref(),
            Some("192.168.1.20")
        );
        let network = parse_cidr("192.168.1.0/24").unwrap();
        assert!(cidr_contains(network, "192.168.1.20"));
        assert!(!cidr_contains(network, "192.168.2.20"));
        assert!(parse_cidr("192.168.1.0/33").is_err());
    }
}
