// Общий код для всех страниц: шапка, вход, корзина, уведомления.
// Подключается из main.js (главная) и catalog.js (каталог).

// Хост берётся из адреса страницы, поэтому localhost и 127.0.0.1
// больше не ломают cookie входа.
const apiHost = location.hostname || "127.0.0.1";
export const API_BASE_URL = `http://${apiHost}:8000`;

const $ = (id) => document.getElementById(id);

const catalogMenu = document.querySelector(".catalog");
const catalogToggle = document.querySelector(".catalog_toggle");

const authButton = $("authButton");
const authOverlay = $("authOverlay");
const authClose = $("authClose");
const authForm = $("authForm");
const authTitle = $("authTitle");
const authDescription = $("authDescription");
const authEmailField = $("authEmailField");
const authUsernameLabel = $("authUsernameLabel");
const authSubmit = $("authSubmit");
const authSwitch = $("authSwitch");
const authMessage = $("authMessage");

const accountControl = $("accountControl");
const accountMenuToggle = $("accountMenuToggle");
const accountMenu = $("accountMenu");
const accountAvatar = $("accountAvatar");
const accountMenuAvatar = $("accountMenuAvatar");
const accountUsername = $("accountUsername");
const accountLogout = $("accountLogout");

const notificationButton = $("notificationButton");
const notificationList = $("notification-list");
const notificationCount = $("notification-count");
const cartButton = $("cartButton");
const cartCount = $("cart-count");
const cartPanel = $("cartPanel");
const cartItems = $("cartItems");

let cart = [];
let notifications = [];
let games = [];
let gamesPromise = null;
let authMode = "login";
let authCloseTimer = null;

const listeners = new Set();

export const getCart = () => cart;
export const getGames = () => games;

/** Страница подписывается и получает вызов при каждом изменении корзины. */
export function onChange(callback) {
  listeners.add(callback);
}

function emit() {
  listeners.forEach((callback) => callback());
}

// ---------- API ----------

export async function apiRequest(path, options = {}) {
  let response;

  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      credentials: "include",
      ...options,
      headers: {
        ...(options.body ? { "Content-Type": "application/json" } : {}),
        ...(options.headers || {}),
      },
    });
  } catch {
    const error = new Error(
      "Не удалось связаться с сервером. Проверьте, что он запущен."
    );
    error.status = 0;
    throw error;
  }

  if (response.status === 204) {
    return null;
  }

  const data = await response.json().catch(() => null);

  if (!response.ok) {
    const detail = data?.detail;
    const message = Array.isArray(detail)
      ? detail
          .map((item) => `${item.loc?.at(-1) || "Поле"}: ${item.msg}`)
          .join(". ")
      : detail || "Ошибка запроса к серверу";
    const error = new Error(message);
    error.status = response.status;
    throw error;
  }

  return data;
}

export function formatPrice(value, currency = "KZT") {
  const number = Number(value);
  if (!Number.isFinite(number)) return "";

  try {
    return new Intl.NumberFormat("ru-RU", {
      style: "currency",
      currency,
      maximumFractionDigits: 0,
    }).format(number);
  } catch {
    return `${number.toLocaleString("ru-RU")} ${currency}`;
  }
}

/** Каталог загружается один раз и кэшируется. */
export function loadGames() {
  if (!gamesPromise) {
    gamesPromise = apiRequest("/api/games")
      .then((list) => {
        games = list;
        return list;
      })
      .catch((error) => {
        gamesPromise = null;
        throw error;
      });
  }
  return gamesPromise;
}

// ---------- Попапы и аккаунт ----------

function setPopupOpen(panel, isOpen) {
  panel.classList.toggle("is_open", isOpen);
  panel.setAttribute("aria-hidden", String(!isOpen));
}

function setAccountMenuOpen(isOpen) {
  accountMenu.classList.toggle("is_open", isOpen);
  accountMenuToggle.setAttribute("aria-expanded", String(isOpen));
}

function setCatalogMenuOpen(isOpen) {
  if (!catalogMenu || !catalogToggle) return;
  catalogMenu.classList.toggle("is_open", isOpen);
  catalogToggle.setAttribute("aria-expanded", String(isOpen));
}

function showAccount(user) {
  const initial = (user.username || "G").charAt(0).toUpperCase();
  authButton.hidden = true;
  accountControl.hidden = false;
  accountAvatar.textContent = initial;
  accountMenuAvatar.textContent = initial;
  accountUsername.textContent = user.username;
}

function showGuest() {
  setAccountMenuOpen(false);
  accountControl.hidden = true;
  authButton.hidden = false;
  cart = [];
  notifications = [];
  renderCart();
  renderNotifications();
}

// ---------- Корзина ----------

function renderCart() {
  cartItems.replaceChildren();

  const totalQuantity = cart.reduce((sum, item) => sum + item.quantity, 0);
  cartCount.textContent = totalQuantity;
  cartCount.hidden = totalQuantity === 0;

  if (cart.length === 0) {
    cartItems.textContent = "Корзина пока пуста";
    emit();
    return;
  }

  cart.forEach((item) => {
    const row = document.createElement("div");
    row.className = "cart_row";

    const name = document.createElement("span");
    name.className = "cart_item_name";
    name.textContent = item.name;

    if (Number(item.price) > 0) {
      const price = document.createElement("small");
      price.className = "cart_item_price";
      price.textContent = `${formatPrice(item.price, item.currency)} × ${item.quantity}`;
      name.appendChild(price);
    }

    const controls = document.createElement("div");
    controls.className = "cart_item_controls";

    const makeButton = (action, text, label, className = "") => {
      const button = document.createElement("button");
      button.type = "button";
      button.textContent = text;
      button.className = className;
      button.dataset.action = action;
      button.dataset.gameId = item.game_id;
      button.setAttribute("aria-label", label);
      return button;
    };

    const quantity = document.createElement("span");
    quantity.textContent = item.quantity;

    controls.append(
      makeButton("minus", "−", "Уменьшить количество"),
      quantity,
      makeButton("plus", "+", "Увеличить количество"),
      makeButton("remove", "×", "Удалить товар", "cart_remove")
    );

    row.append(name, controls);
    cartItems.appendChild(row);
  });

  // Итого — только если все товары в одной валюте
  const currencies = new Set(cart.map((item) => item.currency));
  if (currencies.size === 1) {
    const total = cart.reduce(
      (sum, item) => sum + Number(item.price) * item.quantity,
      0
    );
    if (total > 0) {
      const totalRow = document.createElement("div");
      totalRow.className = "cart_total";
      const label = document.createElement("span");
      label.textContent = "Итого";
      const value = document.createElement("span");
      value.textContent = formatPrice(total, [...currencies][0]);
      totalRow.append(label, value);
      cartItems.appendChild(totalRow);
    }
  }

  emit();
}

export async function fetchCart() {
  try {
    cart = await apiRequest("/api/cart/items");
  } catch (error) {
    if (error.status === 401) {
      cart = [];
    } else {
      console.error(error);
    }
  }
  renderCart();
}

/** Возвращает false, если пользователь не вошёл (и открывает окно входа). */
export async function addToCart(gameId, quantity = 1) {
  try {
    await apiRequest("/api/cart/items", {
      method: "POST",
      body: JSON.stringify({ game_id: gameId, quantity }),
    });
  } catch (error) {
    if (error.status === 401) {
      setAuthMode("login");
      openAuthWindow();
      return false;
    }
    throw error;
  }

  // Уведомление создаёт сервер — просто перечитываем оба списка
  await Promise.all([fetchCart(), fetchNotifications()]);
  return true;
}

export async function removeFromCart(gameId) {
  await apiRequest(`/api/cart/items/${gameId}`, { method: "DELETE" });
  await fetchCart();
}

// ---------- Уведомления ----------

function renderNotifications() {
  notificationList.replaceChildren();

  if (notifications.length === 0) {
    notificationList.textContent = "Пока нет уведомлений";
  } else {
    for (const item of notifications) {
      const row = document.createElement("div");
      row.className = "notification";
      const formattedDate = item.created_at
        ? new Date(item.created_at).toLocaleString("ru-RU")
        : "";
      row.textContent = formattedDate
        ? `${item.text} · ${formattedDate}`
        : item.text;
      notificationList.appendChild(row);
    }
  }

  const unreadCount = notifications.filter((item) => !item.is_read).length;
  notificationCount.textContent = unreadCount;
  notificationCount.hidden = unreadCount === 0;
}

async function fetchNotifications() {
  try {
    notifications = await apiRequest("/api/notifications");
  } catch (error) {
    if (error.status === 401) {
      notifications = [];
    } else {
      console.error(error);
    }
  }
  renderNotifications();
}

async function toggleNotifications() {
  const opening = !notificationList.classList.contains("is_open");
  setPopupOpen(cartPanel, false);
  setPopupOpen(notificationList, opening);

  if (opening && notifications.some((item) => !item.is_read)) {
    try {
      await apiRequest("/api/notifications/read-all", { method: "POST" });
      notifications = notifications.map((item) => ({ ...item, is_read: true }));
    } catch (error) {
      console.error(error);
    }
  }

  renderNotifications();
}

// ---------- Окно входа ----------

function setAuthMode(mode) {
  authMode = mode;
  const isRegister = mode === "register";
  const usernameInput = authForm.elements.username;
  const emailInput = authForm.elements.email;

  authTitle.textContent = isRegister ? "Создание аккаунта" : "Вход в GameUp";
  authDescription.textContent = isRegister
    ? "Зарегистрируйтесь, чтобы пользоваться GameUp"
    : "Войдите, чтобы продолжить";
  authSubmit.textContent = isRegister ? "Зарегистрироваться" : "Войти";
  authSwitch.textContent = isRegister
    ? "Уже есть аккаунт? Войти"
    : "Нет аккаунта? Зарегистрироваться";

  // Email нужен только при регистрации; при входе — имя пользователя ИЛИ email
  authEmailField.hidden = !isRegister;
  emailInput.required = isRegister;
  emailInput.disabled = !isRegister;
  authUsernameLabel.textContent = isRegister
    ? "Имя пользователя"
    : "Имя пользователя или email";
  usernameInput.maxLength = isRegister ? 30 : 254;

  authForm.elements.password.autocomplete = isRegister
    ? "new-password"
    : "current-password";
  authMessage.textContent = "";
}

function openAuthWindow() {
  clearTimeout(authCloseTimer);
  authMessage.textContent = "";
  authOverlay.hidden = false;
  authOverlay.classList.remove("is_closing");
  authForm.elements.username.focus();
}

function closeAuthWindow() {
  if (authOverlay.hidden) return;
  authOverlay.classList.add("is_closing");
  clearTimeout(authCloseTimer);

  authCloseTimer = setTimeout(() => {
    authOverlay.hidden = true;
    authOverlay.classList.remove("is_closing");
  }, 250);
}

async function restoreLogin() {
  try {
    const user = await apiRequest("/api/auth/me");
    showAccount(user);
    await Promise.all([fetchCart(), fetchNotifications()]);
  } catch {
    showGuest();
  }
}

// ---------- Обработчики ----------

catalogToggle?.addEventListener("click", () => {
  setCatalogMenuOpen(!catalogMenu.classList.contains("is_open"));
});

notificationButton.addEventListener("click", toggleNotifications);

authButton.addEventListener("click", () => {
  setAuthMode("login");
  openAuthWindow();
});

authClose.addEventListener("click", closeAuthWindow);

authOverlay.addEventListener("click", (event) => {
  if (event.target === authOverlay) closeAuthWindow();
});

authSwitch.addEventListener("click", () => {
  setAuthMode(authMode === "login" ? "register" : "login");
});

authForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  authMessage.textContent = "";
  authSubmit.disabled = true;

  const formData = new FormData(authForm);
  const username = String(formData.get("username") || "").trim();
  const email = String(formData.get("email") || "").trim().toLowerCase();
  const password = String(formData.get("password") || "");

  try {
    if (authMode === "register") {
      await apiRequest("/api/auth/register", {
        method: "POST",
        body: JSON.stringify({ username, email, password }),
      });
    }

    const result = await apiRequest("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    });

    showAccount(result.user);
    setAccountMenuOpen(false);
    closeAuthWindow();
    authForm.reset();
    await Promise.all([fetchCart(), fetchNotifications()]);
  } catch (error) {
    authMessage.textContent = error.message;
  } finally {
    authSubmit.disabled = false;
  }
});

accountMenuToggle.addEventListener("click", () => {
  setAccountMenuOpen(!accountMenu.classList.contains("is_open"));
});

accountLogout.addEventListener("click", async () => {
  try {
    await apiRequest("/api/auth/logout", { method: "POST" });
    showGuest();
  } catch (error) {
    console.error(error);
  }
});

cartButton.addEventListener("click", async () => {
  const opening = !cartPanel.classList.contains("is_open");
  setPopupOpen(notificationList, false);
  setPopupOpen(cartPanel, opening);

  if (opening) {
    await fetchCart();
  }
});

cartItems.addEventListener("click", async (event) => {
  const button = event.target.closest("button[data-action]");
  if (!button) return;
  event.stopPropagation();

  const gameId = Number(button.dataset.gameId);
  const action = button.dataset.action;
  const item = cart.find((entry) => entry.game_id === gameId);
  if (!item) return;

  try {
    if (action === "plus") {
      await apiRequest(`/api/cart/items/${gameId}`, {
        method: "PATCH",
        body: JSON.stringify({ quantity: Math.min(item.quantity + 1, 99) }),
      });
    } else if (action === "minus") {
      await apiRequest(`/api/cart/items/${gameId}`, {
        method: "PATCH",
        body: JSON.stringify({ quantity: item.quantity - 1 }),
      });
    } else if (action === "remove") {
      await apiRequest(`/api/cart/items/${gameId}`, { method: "DELETE" });
    }
    await fetchCart();
  } catch (error) {
    console.error(error);
  }
});

document.addEventListener("click", (event) => {
  if (catalogMenu && !catalogMenu.contains(event.target)) {
    setCatalogMenuOpen(false);
  }

  if (!accountControl.contains(event.target)) {
    setAccountMenuOpen(false);
  }

  if (!event.target.closest(".notifications")) {
    setPopupOpen(notificationList, false);
  }

  if (!event.target.closest(".cart")) {
    setPopupOpen(cartPanel, false);
  }
});

document.addEventListener("keydown", (event) => {
  if (event.key !== "Escape") return;

  setCatalogMenuOpen(false);
  setAccountMenuOpen(false);
  setPopupOpen(notificationList, false);
  setPopupOpen(cartPanel, false);
  closeAuthWindow();
});

// ---------- Старт ----------

setAuthMode("login");
renderNotifications();
renderCart();
restoreLogin();
