#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use tauri::{
    Manager, WebviewWindowBuilder, WindowEvent,
    menu::{Menu, MenuItem},
    tray::{TrayIconBuilder, TrayIconEvent},
    Emitter,
};

fn main() {
    tauri::Builder::default()
        .plugin(tauri_plugin_global_shortcut::Builder::new().build())
        .plugin(tauri_plugin_opener::init())
        .setup(|app| {
            let window = app.get_webview_window("main").unwrap();
            
            // Configura janela como overlay transparente
            window.set_decorations(false).unwrap();
            window.set_always_on_top(true).unwrap();
            window.set_skip_taskbar(true).unwrap();
            window.set_visible(true).unwrap();
            
            // Permite arrastar a janela
            #[cfg(target_os = "windows")]
            {
                use tauri::WebviewWindowExt;
                window.set_drag_drop_handler(Box::new(|_| {})).unwrap();
            }
            
            // Menu de system tray
            let quit = MenuItem::with_id(app, "quit", "Sair", true, None::<&str>).unwrap();
            let show_hide = MenuItem::with_id(app, "show_hide", "Mostrar/Ocultar", true, None::<&str>).unwrap();
            let menu = Menu::with_items(app, &[&show_hide, &quit]).unwrap();
            
            TrayIconBuilder::new()
                .icon(app.default_window_icon().unwrap().clone())
                .menu(&menu)
                .on_menu_event(|app, event| {
                    match event.id.as_ref() {
                        "quit" => {
                            app.exit(0);
                        }
                        "show_hide" => {
                            if let Some(window) = app.get_webview_window("main") {
                                let visible = window.is_visible().unwrap();
                                window.set_visible(!visible).unwrap();
                            }
                        }
                        _ => {}
                    }
                })
                .on_tray_icon_event(|tray, event| {
                    if let TrayIconEvent::Click { .. } = event {
                        if let Some(window) = tray.app_handle().get_webview_window("main") {
                            let visible = window.is_visible().unwrap();
                            window.set_visible(!visible).unwrap();
                        }
                    }
                })
                .build(app)?;
            
            Ok(())
        })
        .on_window_event(|window, event| {
            match event {
                WindowEvent::CloseRequested { api, .. } => {
                    // Esconde em vez de fechar
                    api.prevent_close();
                    window.hide().unwrap();
                }
                _ => {}
            }
        })
        .invoke_handler(tauri::generate_handler![
            greet,
            set_state,
            set_muted,
            set_paused,
            send_visemes,
        ])
        .run(tauri::generate_context!())
        .expect("erro ao executar aplicação Tauri");
}

#[tauri::command]
fn greet(name: &str) -> String {
    format!("Olá, {}! Eu sou a Mel.", name)
}

#[tauri::command]
fn set_state(state: &str) -> Result<(), String> {
    // Emite evento para o frontend
    // O frontend escuta via window.__TAURI__.event.listen
    Ok(())
}

#[tauri::command]
fn set_muted(muted: bool) -> Result<(), String> {
    Ok(())
}

#[tauri::command]
fn set_paused(paused: bool) -> Result<(), String> {
    Ok(())
}

#[tauri::command]
fn send_visemes(visemes: Vec<serde_json::Value>) -> Result<(), String> {
    Ok(())
}