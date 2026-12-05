fn main() {
    let build_date = std::env::var("WALLVISION_BUILD_DATE")
        .unwrap_or_else(|_| "unknown".to_string());
    println!("cargo:rustc-env=WALLVISION_BUILD_DATE={build_date}");
    println!("cargo:rerun-if-env-changed=WALLVISION_BUILD_DATE");
}
