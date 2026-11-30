#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

#[tauri::command]
fn platform() -> &'static str {
    std::env::consts::OS
}

#[tauri::command]
async fn save_session(document: String) -> Result<bool, String> {
    let file = rfd::AsyncFileDialog::new()
        .set_file_name("robot.studio.json")
        .save_file()
        .await;
    if let Some(file) = file {
        file.write(document.as_bytes())
            .await
            .map_err(|e| e.to_string())?;
        return Ok(true);
    }
    Ok(false)
}

fn main() {
    tauri::Builder::default()
        .invoke_handler(tauri::generate_handler![platform, save_session])
        .run(tauri::generate_context!())
        .expect("Robot Arm Studio failed to start");
}
