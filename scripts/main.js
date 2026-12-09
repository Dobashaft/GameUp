// Главная страница
import {
  addToCart,
  removeFromCart,
  getCart,
  getGames,
  loadGames,
  onChange,
} from "./common.js";

const cartButtons = [...document.querySelectorAll(".new_game_cart_button")];
let gamesLoaded = false;

/**
 * Находит id игры в базе для карточки на главной.
 * 1) если в HTML указан data-game-id — берём его (надёжнее всего);
 * 2) иначе ищем игру по названию без учёта регистра.
 */
function findGameId(card) {
  const fromAttribute = Number(card?.dataset.gameId);
  if (fromAttribute) return fromAttribute;

  const name = card
    ?.querySelector(".new_game_name")
    ?.textContent.trim()
    .toLowerCase();
  if (!name) return null;

  const game = getGames().find((entry) => entry.name.trim().toLowerCase() === name);
  return game ? game.id : null;
}

function isInCart(gameId) {
  return getCart().some((item) => item.game_id === gameId);
}

function syncCardButtons() {
  for (const button of cartButtons) {
    const gameId = findGameId(button.closest(".new_game_card"));
    const missing = gamesLoaded && gameId === null;
    const isAdded = gameId !== null && isInCart(gameId);

    button.disabled = missing;
    button.textContent = missing
      ? "Скоро в продаже"
      : isAdded
        ? "Удалить из корзины"
        : "Добавить в корзину";
    button.classList.toggle("is_added", isAdded);
    button.setAttribute("aria-pressed", String(isAdded));
  }
}

for (const button of cartButtons) {
  button.addEventListener("click", async () => {
    const gameId = findGameId(button.closest(".new_game_card"));
    if (gameId === null) return;

    button.disabled = true;
    try {
      if (isInCart(gameId)) {
        await removeFromCart(gameId);
      } else {
        await addToCart(gameId);
      }
    } catch (error) {
      console.error(error);
    } finally {
      button.disabled = false;
      syncCardButtons();
    }
  });
}

onChange(syncCardButtons);

loadGames()
  .then(() => {
    gamesLoaded = true;
    syncCardButtons();
  })
  .catch((error) => console.error(error));

// Избранное
document.querySelectorAll(".favorite_button").forEach((button) => {
  button.addEventListener("click", () => {
    const isFavorite = button.getAttribute("aria-pressed") === "true";
    button.setAttribute("aria-pressed", String(!isFavorite));
    button.setAttribute(
      "aria-label",
      isFavorite ? "Добавить в избранное" : "Убрать из избранного"
    );
  });
});

// Кнопки «Подробнее» ведут в нужную категорию каталога
document.querySelectorAll(".card_buy[data-href]").forEach((button) => {
  button.addEventListener("click", () => {
    location.href = button.dataset.href;
  });
});

// Поиск на главной: Enter переводит в каталог с готовым запросом
document.getElementById("homeSearch")?.addEventListener("keydown", (event) => {
  if (event.key !== "Enter") return;
  const query = event.target.value.trim();
  if (!query) return;
  location.href = `./catalog/index.html?q=${encodeURIComponent(query)}`;
});
