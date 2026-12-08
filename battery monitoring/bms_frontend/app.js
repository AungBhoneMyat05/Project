const API_BASE = "http://127.0.0.1:8000/api/v1";
let telemetryChart = null;
let telemetryRefreshInFlight = false;

// 1. LOGIN PAGE
const loginForm = document.getElementById("loginForm");
if (loginForm) {
  loginForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const errorEl = document.getElementById("loginError");
    errorEl.textContent = "";

    const username = document.getElementById("username").value.trim();
    const password = document.getElementById("password").value;

    try {
      const res = await fetch(`${API_BASE}/auth/login/`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username, password }),
      });

      if (!res.ok) throw new Error("Invalid username or password.");

      const data = await res.json();
      localStorage.setItem("access_token", data.access);
      localStorage.setItem("refresh_token", data.refresh);
      localStorage.setItem("username", username);
      try {
        const meRes = await fetch(`${API_BASE}/auth/me/`, {
          headers: { Authorization: `Bearer ${data.access}` },
        });
        if (meRes.ok) {
          const me = await meRes.json();
          localStorage.setItem("role", me.role);
          localStorage.setItem("is_superuser", String(me.is_superuser));
        }
      } catch (_) {
        // Dashboard access checks will use the API response as the source of truth.
      }
      window.location.href = "dashboard.html";
    } catch (err) {
      errorEl.textContent = err.message;
    }
  });
}

// 2. REGISTRATION PAGE
const registerForm = document.getElementById("registerForm");
if (registerForm) {
  registerForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const errorEl = document.getElementById("registerError");
    errorEl.textContent = "";

    const payload = {
      username: document.getElementById("regUsername").value.trim(),
      email: document.getElementById("regEmail").value.trim(),
      password: document.getElementById("regPassword").value,
      role: document.getElementById("regRole").value,
    };

    try {
      const res = await fetch(`${API_BASE}/auth/register/`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });

      const contentType = res.headers.get("content-type") || "";
      const data = contentType.includes("application/json") ? await res.json() : null;

      if (!res.ok) {
        if (data) {
          const firstErr = Object.values(data)[0];
          throw new Error(Array.isArray(firstErr) ? firstErr[0] : "Registration failed.");
        }
        throw new Error(`Registration failed (HTTP ${res.status}).`);
      }

      alert("Registration successful! Please log in.");
      window.location.href = "index.html";
    } catch (err) {
      errorEl.textContent = err.message;
    }
  });
}

// 3. DASHBOARD PAGE
const batterySelect = document.getElementById("batterySelect");
if (batterySelect) {
  const token = localStorage.getItem("access_token");
  if (!token) {
    window.location.href = "index.html";
  }

  const signedInUsername = localStorage.getItem("username") || "User";
  document.getElementById("userDisplay").textContent = signedInUsername;
  document.getElementById("roleDisplay").textContent = localStorage.getItem("role") || "User";
  document.getElementById("profileAvatar").textContent = signedInUsername.charAt(0).toUpperCase();
  document.getElementById("headerAvatar").textContent = signedInUsername.charAt(0).toUpperCase();

  document.getElementById("logoutBtn").addEventListener("click", () => {
    localStorage.clear();
    window.location.href = "index.html";
  });

  async function authFetch(endpoint) {
    const res = await fetch(`${API_BASE}${endpoint}`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    if (res.status === 401) {
      localStorage.clear();
      window.location.href = "index.html";
      return null;
    }
    return res.json();
  }

  const adminPanel = document.getElementById("adminPanel");
  const adminUsersBody = document.getElementById("adminUsersBody");
  const createUserForm = document.getElementById("createUserForm");
  const adminUserMessage = document.getElementById("adminUserMessage");

  async function loadAdminUsers() {
    const users = await authFetch("/auth/users/");
    if (!users) return;

    adminUsersBody.innerHTML = users.map((user) => `
      <tr>
        <td>${escapeHtml(user.username)}</td>
        <td>${escapeHtml(user.email || "—")}</td>
        <td>
          <select class="admin-role-select" data-user-id="${user.id}" ${user.is_superuser ? "disabled" : ""}>
            ${["TECHNICIAN", "ENGINEER", "ADMIN"].map((role) =>
              `<option value="${role}" ${user.role === role ? "selected" : ""}>${role}</option>`
            ).join("")}
          </select>
        </td>
        <td><span class="access-status ${user.is_active ? "access-enabled" : "access-disabled"}">${user.is_active ? "Enabled" : "Disabled"}</span></td>
        <td>
          ${user.is_superuser
            ? "<span class=\"superuser-label\">Superuser</span>"
            : `<button type="button" class="access-toggle" data-user-id="${user.id}" data-active="${user.is_active}">
                ${user.is_active ? "Disable" : "Enable"}
              </button>`}
        </td>
      </tr>
    `).join("");
  }

  function escapeHtml(value) {
    const element = document.createElement("div");
    element.textContent = String(value);
    return element.innerHTML;
  }

  async function setupAdminPanel() {
    const me = await authFetch("/auth/me/");
    if (!me) return;

    const isAdmin = me.is_superuser || me.role === "ADMIN";
    localStorage.setItem("role", me.role);
    document.getElementById("roleDisplay").textContent = me.role;
    document.getElementById("usersNav").hidden = !isAdmin;
    if (!isAdmin) {
      adminPanel.hidden = true;
      navigate("dashboard");
      return;
    }

    adminPanel.hidden = false;
    await loadAdminUsers();
    navigate(window.location.hash.slice(1) || "dashboard");

    createUserForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      adminUserMessage.textContent = "";

      const payload = {
        username: document.getElementById("newUsername").value.trim(),
        email: document.getElementById("newEmail").value.trim(),
        password: document.getElementById("newPassword").value,
        role: document.getElementById("newRole").value,
      };

      const res = await fetch(`${API_BASE}/auth/users/`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify(payload),
      });
      const data = await res.json();

      if (!res.ok) {
        adminUserMessage.textContent = data.detail || "Unable to create user.";
        adminUserMessage.className = "admin-user-message error";
        return;
      }

      createUserForm.reset();
      adminUserMessage.textContent = `Created and enabled ${data.username}.`;
      adminUserMessage.className = "admin-user-message success";
      await loadAdminUsers();
    });

    adminUsersBody.addEventListener("change", async (event) => {
      if (!event.target.classList.contains("admin-role-select")) return;
      await updateUser(event.target.dataset.userId, { role: event.target.value });
    });

    adminUsersBody.addEventListener("click", async (event) => {
      if (!event.target.classList.contains("access-toggle")) return;
      const isActive = event.target.dataset.active === "true";
      await updateUser(event.target.dataset.userId, { is_active: !isActive });
    });
  }

  async function updateUser(userId, payload) {
    const res = await fetch(`${API_BASE}/auth/users/${userId}/`, {
      method: "PATCH",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(payload),
    });

    if (!res.ok) {
      const data = await res.json();
      adminUserMessage.textContent = data.detail || "Unable to update user.";
      adminUserMessage.className = "admin-user-message error";
      return;
    }

    adminUserMessage.textContent = "User access updated.";
    adminUserMessage.className = "admin-user-message success";
    await loadAdminUsers();
  }

  async function loadBatteries() {
    const batteries = await authFetch("/batteries/");
    if (!batteries || batteries.length === 0) {
      batterySelect.innerHTML = `<option value="">No batteries found</option>`;
      return;
    }

    batterySelect.innerHTML = batteries
      .map((b) => `<option value="${b.id}">${b.battery_code} — ${b.location} (${b.status})</option>`)
      .join("");

    loadBatteryDashboard(batteries[0].id);
  }

  async function loadBatteryDashboard(batteryId) {
    if (telemetryRefreshInFlight) return;
    telemetryRefreshInFlight = true;
    let data;
    try {
      data = await authFetch(`/batteries/${batteryId}/dashboard/`);
    } catch (error) {
      telemetryRefreshInFlight = false;
      console.error("Unable to refresh battery telemetry.", error);
      return;
    }
    if (!data) {
      telemetryRefreshInFlight = false;
      return;
    }

    const { battery, readings, alerts } = data;
    document.getElementById("aiBatteryName").textContent =
      `${battery.model.manufacturer} ${battery.model.model_name}`;
    document.getElementById("aiBatteryLocation").textContent = battery.location;
    document.getElementById("aiBatteryStatus").textContent = battery.status;

    document.getElementById("batteryMeta").innerHTML = `
      <span><strong>Model:</strong> ${battery.model.manufacturer} ${battery.model.model_name}</span>
      <span><strong>Chemistry:</strong> ${battery.model.chemistry}</span>
      <span><strong>Location:</strong> ${battery.location}</span>
      <span><strong>Status:</strong> ${battery.status}</span>
    `;

    const latest = readings[readings.length - 1];
    document.getElementById("kpiSoc").textContent = latest ? `${latest.soc_percent}%` : "—";
    document.getElementById("kpiVoltage").textContent = latest ? `${latest.voltage_v} V` : "—";
    document.getElementById("kpiCurrent").textContent = latest ? `${latest.current_a} A` : "—";
    document.getElementById("kpiTemp").textContent = latest ? `${latest.temperature_c} °C` : "—";

    renderChart(readings);

    const alertsBody = document.getElementById("alertsTableBody");
    alertsBody.innerHTML = alerts.length
      ? alerts
          .map(
            (a) => `
          <tr>
            <td><span class="badge badge-${a.severity}">${a.severity}</span></td>
            <td>${a.alert_type}</td>
            <td>${a.review_status}</td>
          </tr>`
          )
          .join("")
      : `<tr><td colspan="3">No alerts for this battery.</td></tr>`;

    const readingsBody = document.getElementById("readingsTableBody");
    const recentReadings = [...readings].reverse().slice(0, 20);
    readingsBody.innerHTML = recentReadings.length
      ? recentReadings
          .map(
            (r) => `
          <tr>
            <td>${new Date(r.recorded_at).toLocaleString()}</td>
            <td>${r.voltage_v}</td>
            <td>${r.current_a}</td>
            <td>${r.temperature_c}</td>
            <td>${r.soc_percent}</td>
            <td>${r.power_kw ?? "—"}</td>
          </tr>`
          )
          .join("")
      : `<tr><td colspan="6">No readings available.</td></tr>`;

    telemetryRefreshInFlight = false;
  }

  function renderChart(readings) {
    const ctx = document.getElementById("telemetryChart").getContext("2d");
    const datasetVisibility = telemetryChart
      ? telemetryChart.data.datasets.reduce((visibility, dataset, index) => {
          visibility[dataset.label] = telemetryChart.isDatasetVisible(index);
          return visibility;
        }, {})
      : {};
    const labels = readings.map((r) =>
      new Date(r.recorded_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })
    );

    if (telemetryChart) {
      telemetryChart.destroy();
    }

    telemetryChart = new Chart(ctx, {
      type: "line",
      data: {
        labels,
        datasets: [
          {
            label: "Voltage (V)",
            data: readings.map((r) => Number(r.voltage_v)),
            borderColor: "#3b82f6",
            tension: 0.3,
            pointRadius: 1,
          },
          {
            label: "SoC (%)",
            data: readings.map((r) => Number(r.soc_percent)),
            borderColor: "#10b981",
            tension: 0.3,
            pointRadius: 1,
          },
          {
            label: "Temp (°C)",
            data: readings.map((r) => Number(r.temperature_c)),
            borderColor: "#f59e0b",
            tension: 0.3,
            pointRadius: 1,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: true,
        plugins: {
          legend: {
            labels: {
              color: "#475569",
              usePointStyle: true,
              boxWidth: 8,
              padding: 16,
            },
          },
        },
        scales: {
          x: { ticks: { color: "#64748b" }, grid: { color: "#e2e8f0" } },
          y: { ticks: { color: "#64748b" }, grid: { color: "#e2e8f0" } },
        },
      },
    });

    telemetryChart.data.datasets.forEach((dataset, index) => {
      if (Object.prototype.hasOwnProperty.call(datasetVisibility, dataset.label)) {
        telemetryChart.setDatasetVisibility(index, datasetVisibility[dataset.label]);
      }
    });
    telemetryChart.update();
  }

  batterySelect.addEventListener("change", (e) => {
    if (e.target.value) loadBatteryDashboard(e.target.value);
  });

  setInterval(() => {
    if (batterySelect.value) {
      loadBatteryDashboard(batterySelect.value);
    }
  }, 10000);

  function navigate(route) {
    const allowedRoutes = ["dashboard", "users", "ai"];
    const target = allowedRoutes.includes(route) ? route : "dashboard";
    if (target === "users" && document.getElementById("usersNav").hidden) {
      route = "dashboard";
      window.location.hash = "dashboard";
      return;
    }

    document.querySelectorAll(".workspace-page").forEach((page) => {
      page.hidden = page.id !== `page-${target}`;
      page.classList.toggle("active", page.id === `page-${target}`);
    });
    document.querySelectorAll(".nav-item").forEach((item) => {
      item.classList.toggle("active", item.dataset.route === target);
    });

    const titles = {
      dashboard: ["Battery monitoring", "Battery Dashboard"],
      users: ["Administration", "Users and Permissions"],
      ai: ["Assistant workspace", "AI Scratchpad"],
    };
    document.getElementById("workspaceEyebrow").textContent = titles[target][0];
    document.getElementById("workspaceTitle").textContent = titles[target][1];
    document.getElementById("batteryPicker").hidden = target !== "dashboard";
  }

  document.querySelectorAll("[data-route]").forEach((control) => {
    control.addEventListener("click", () => {
      window.location.hash = control.dataset.route;
    });
  });

  document.getElementById("batteryTypesNav").addEventListener("click", () => {
    window.location.href = "battery-types.html";
  });

  window.addEventListener("hashchange", () => navigate(window.location.hash.slice(1)));

  const chatForm = document.getElementById("chatForm");
  chatForm.addEventListener("submit", (event) => {
    event.preventDefault();
    const input = document.getElementById("chatInput");
    const question = input.value.trim();
    if (!question) return;

    const transcript = document.getElementById("chatTranscript");
    transcript.insertAdjacentHTML("beforeend",
      `<div class="chat-message user">${escapeHtml(question)}</div>`);
    transcript.insertAdjacentHTML("beforeend",
      `<div class="chat-message assistant">This scratch workspace is ready for an AI integration. Select the battery and describe the diagnostic request.</div>`);
    input.value = "";
    transcript.scrollTop = transcript.scrollHeight;
  });

  loadBatteries();
  setupAdminPanel();
  navigate(window.location.hash.slice(1) || "dashboard");
}