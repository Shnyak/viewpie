(function () {
  "use strict";
  var token = "";
  var editingCamera = null;
  var $ = function (id) { return document.getElementById(id); };
  var api = async function (path, options) {
    options = options || {};
    options.headers = Object.assign({}, options.headers || {}, { "Authorization": "Bearer " + token });
    if (options.body && !options.headers["Content-Type"]) options.headers["Content-Type"] = "application/json";
    var response = await fetch(path, options);
    if (response.status === 401) throw new Error("Неверный API-токен или истекла авторизация.");
    var type = response.headers.get("content-type") || "";
    var body = type.indexOf("application/json") >= 0 ? await response.json() : await response.text();
    if (!response.ok) throw new Error((body && body.error) || (body && body.message) || ("HTTP " + response.status));
    return body;
  };
  var toast = function (message, isError) {
    $("toast").textContent = message;
    $("toast").className = "toast show" + (isError ? " error-toast" : "");
    window.setTimeout(function () { $("toast").className = "toast"; }, 3500);
  };
  var showError = function (id, error) { $(id).textContent = error.message || String(error); };
  var connect = async function (candidate) {
    token = candidate;
    await api("/api/status");
    $("login").hidden = true;
    $("manager").hidden = false;
    $("connection").textContent = "Подключено";
    $("connection").classList.add("online");
    await refreshAll();
  };
  var refreshAll = async function () {
    await Promise.all([loadStatus(), loadCameras(), loadPanels(), loadSettings()]);
  };
  var loadStatus = async function () {
    var s = await api("/api/status");
    var items = [
      ["Версия", s.software_version], ["Активная панель", s.active_panel_name || s.active_panel],
      ["Камеры", (s.cameras || []).length], ["Активные потоки", s.active_streams],
      ["Панелей", s.panels_count], ["Экран", s.screen_off ? "Выключен" : "Включён"],
      ["CPU", s.cpu_load_percent == null ? "—" : Math.round(s.cpu_load_percent) + "%"],
      ["Температура", s.cpu_temp_c == null ? "—" : s.cpu_temp_c.toFixed(1) + " °C"],
      ["Время работы", s.uptime]
    ];
    $("status-grid").innerHTML = items.map(function (item) {
      return '<article class="stat"><span>' + escapeHtml(item[0]) + '</span><strong>' + escapeHtml(String(item[1] == null ? "—" : item[1])) + '</strong></article>';
    }).join("");
  };
  var loadCameras = async function () {
    var cameras = await api("/api/cameras");
    $("camera-list").innerHTML = cameras.map(function (camera) {
      return '<article class="list-item"><div><strong>' + escapeHtml(camera.name) + '</strong><small>' +
        (camera.running ? "Поток активен" : "Ожидает") + " · используется панелями: " + camera.ref_count +
        '</small></div><div class="actions"><span class="status-pill">' + escapeHtml(camera.decoder || "auto") +
        '</span><button class="secondary camera-test" data-name="' + escapeAttr(camera.name) + '">Проверить</button>' +
        '<button class="secondary camera-edit" data-name="' + escapeAttr(camera.name) + '">Изменить</button>' +
        '<button class="danger camera-delete" data-name="' + escapeAttr(camera.name) + '">Удалить</button></div></article>';
    }).join("") || '<p class="muted">Камеры ещё не добавлены.</p>';
    Array.prototype.forEach.call(document.querySelectorAll(".camera-edit"), function (button) {
      button.addEventListener("click", async function () {
        try {
          var camera = (await api("/api/cameras")).find(function (item) { return item.name === button.dataset.name; });
          if (!camera) throw new Error("Камера не найдена.");
          editingCamera = camera.name;
          $("camera-name").value = camera.name;
          $("camera-name").readOnly = true;
          $("camera-url").value = camera.url;
          $("camera-fullscreen").value = camera.fullscreen_url || "";
          $("camera-decoder").value = camera.decoder || "auto";
          $("camera-submit").textContent = "Сохранить изменения";
          $("camera-form").hidden = false;
          $("camera-error").textContent = "";
        } catch (error) { toast(error.message, true); }
      });
    });
    Array.prototype.forEach.call(document.querySelectorAll(".camera-delete"), function (button) {
      button.addEventListener("click", async function () {
        var name = button.dataset.name;
        if (!window.confirm("Удалить камеру «" + name + "»? Камера, используемая панелями, не будет удалена.")) return;
        try {
          await api("/api/cameras/" + encodeURIComponent(name), { method: "DELETE" });
          await loadCameras(); await loadPanels(); await loadStatus(); toast("Камера удалена.");
        } catch (error) { toast(error.message, true); }
      });
    });
    Array.prototype.forEach.call(document.querySelectorAll(".camera-test"), function (button) {
      button.addEventListener("click", async function () {
        button.disabled = true;
        try {
          var result = await api("/api/cameras/" + encodeURIComponent(button.dataset.name) + "/test", { method: "POST" });
          toast(result.ok ? "RTSP доступен" + (result.latency_ms == null ? "." : " · " + result.latency_ms + " мс") : (result.error || "Проверка не пройдена"), !result.ok);
        } catch (error) { toast(error.message, true); }
        finally { button.disabled = false; }
      });
    });
  };
  var loadPanels = async function () {
    var data = await api("/api/panels");
    $("panel-list").innerHTML = (data.panels || []).map(function (panel) {
      var active = data.active === panel.id;
      return '<article class="list-item"><div><strong>' + escapeHtml(panel.name) + '</strong><small>' +
        escapeHtml(panel.id) + " · камер: " + panel.camera_count + '</small></div>' +
        (active ? '<span class="status-pill active-pill">Активна</span>' :
        '<button class="secondary activate-panel" data-id="' + escapeAttr(panel.id) + '">Показать</button>') + '</article>';
    }).join("") || '<p class="muted">Панели ещё не созданы.</p>';
    Array.prototype.forEach.call(document.querySelectorAll(".activate-panel"), function (button) {
      button.addEventListener("click", async function () {
        try { await api("/api/panels/" + encodeURIComponent(button.dataset.id) + "/activate", { method: "POST" }); await loadPanels(); await loadStatus(); toast("Панель переключена."); }
        catch (error) { toast(error.message, true); }
      });
    });
  };
  var loadSettings = async function () {
    var s = await api("/api/settings");
    $("rotation").value = s.rotation_interval;
    $("fullscreen-timeout").value = s.fullscreen_timeout;
    $("spacing").value = s.spacing;
    $("pause-off-screen").checked = !!s.pause_off_screen;
  };
  var escapeHtml = function (value) {
    return String(value).replace(/[&<>"']/g, function (ch) {
      return ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[ch];
    });
  };
  var escapeAttr = escapeHtml;

  $("login-form").addEventListener("submit", async function (event) {
    event.preventDefault();
    $("login-error").textContent = "";
    try { await connect($("token").value.trim()); $("token").value = ""; }
    catch (error) { token = ""; showError("login-error", error); }
  });
  $("refresh").addEventListener("click", function () { refreshAll().then(function () { toast("Данные обновлены."); }).catch(function (e) { toast(e.message, true); }); });
  $("logout").addEventListener("click", function () { token = ""; $("manager").hidden = true; $("login").hidden = false; $("connection").textContent = "Не подключено"; $("connection").classList.remove("online"); });
  $("camera-add-toggle").addEventListener("click", function () {
    editingCamera = null;
    $("camera-form").reset();
    $("camera-name").readOnly = false;
    $("camera-submit").textContent = "Сохранить камеру";
    $("camera-form").hidden = !$("camera-form").hidden;
  });
  $("camera-cancel").addEventListener("click", function () {
    editingCamera = null; $("camera-form").reset(); $("camera-name").readOnly = false;
    $("camera-submit").textContent = "Сохранить камеру"; $("camera-form").hidden = true;
  });
  $("camera-form").addEventListener("submit", async function (event) {
    event.preventDefault(); $("camera-error").textContent = "";
    var name = $("camera-name").value.trim(), url = $("camera-url").value.trim(), full = $("camera-fullscreen").value.trim();
    var payload = { name: name, url: url, fullscreen_url: full || null, decoder: $("camera-decoder").value };
    try {
      if (editingCamera) await api("/api/cameras/" + encodeURIComponent(editingCamera), { method: "PUT", body: JSON.stringify(payload) });
      else await api("/api/cameras", { method: "POST", body: JSON.stringify(payload) });
      editingCamera = null; $("camera-form").reset(); $("camera-name").readOnly = false;
      $("camera-submit").textContent = "Сохранить камеру"; $("camera-form").hidden = true;
      await loadCameras(); await loadStatus(); toast("Камера сохранена.");
    } catch (error) { showError("camera-error", error); }
  });
  $("screen-on").addEventListener("click", async function () { try { await api("/api/resume", { method: "POST" }); await loadStatus(); toast("Экран включён."); } catch (e) { toast(e.message, true); } });
  $("screen-off").addEventListener("click", async function () { try { await api("/api/pause", { method: "POST" }); await loadStatus(); toast("Экран выключен."); } catch (e) { toast(e.message, true); } });
  $("settings-form").addEventListener("submit", async function (event) {
    event.preventDefault();
    var patch = {
      rotation_interval: Number($("rotation").value),
      fullscreen_timeout: Number($("fullscreen-timeout").value),
      spacing: Number($("spacing").value),
      pause_off_screen: $("pause-off-screen").checked
    };
    try { await api("/api/settings", { method: "PUT", body: JSON.stringify(patch) }); $("settings-message").textContent = "Настройки сохранены."; toast("Настройки сохранены."); }
    catch (e) { $("settings-message").textContent = e.message; }
  });
  Array.prototype.forEach.call(document.querySelectorAll(".tab"), function (button) {
    button.addEventListener("click", function () {
      Array.prototype.forEach.call(document.querySelectorAll(".tab"), function (b) { b.classList.toggle("active", b === button); });
      Array.prototype.forEach.call(document.querySelectorAll(".tab-page"), function (page) { page.hidden = page.id !== "tab-" + button.dataset.tab; });
    });
  });
}());
