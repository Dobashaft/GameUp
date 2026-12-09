// Страница каталога
import {
  addToCart,
  formatPrice,
  getCart,
  getGames,
  loadGames,
  onChange,
} from "./common.js";

const productsContainer = document.getElementById("catalogProducts");
const catalogMessage = document.getElementById("catalogMessage");
const searchInput = document.getElementById("catalogSearch");
const categoryGrid = document.getElementById("catalogCategories");
const allCategoriesLink = document.getElementById("allCategoriesLink");
const catalogTitle = document.getElementById("catalogTitle");
const subcategoriesContainer = document.getElementById("catalogSubcategories");

const categoryNames = {
  games: "Игры",
  "gift-cards": "Подарочные карты",
  subscriptions: "Подписки",
  marketplace: "Торговая площадка",
};

const categorySubcategories = {
  games: [
    { slug: "all", label: "Все игры" },
    { slug: "pc", label: "ПК" },
    { slug: "ps", label: "PlayStation" },
    { slug: "xbox", label: "Xbox" },
    { slug: "other", label: "Другие платформы" },
  ],
  "gift-cards": [
    { slug: "all", label: "Все карты" },
    { slug: "steam", label: "Steam" },
    { slug: "roblox", label: "Roblox" },
    { slug: "other-games", label: "Другие игры" },
  ],
  subscriptions: [
    { slug: "all", label: "Все подписки" },
    { slug: "spotify", label: "Spotify Premium" },
    { slug: "apple-music", label: "Apple Music" },
    { slug: "other", label: "Другие подписки" },
  ],
};

// ---------- Параметры из адреса ----------

const params = new URLSearchParams(location.search);

const requestedCategory = params.get("category");
const selectedCategory = Object.hasOwn(categoryNames, requestedCategory)
  ? requestedCategory
  : null;

// Подкатегория из URL принимается только если она есть в списке
let selectedSubcategory = "all";
const requestedSubcategory = params.get("subcategory");
if (
  selectedCategory &&
  categorySubcategories[selectedCategory]?.some(
    (item) => item.slug === requestedSubcategory
  )
) {
  selectedSubcategory = requestedSubcategory;
}

searchInput.value = params.get("q") || "";

if (selectedCategory) {
  categoryGrid.hidden = true;
  allCategoriesLink.hidden = false;
  catalogTitle.textContent = categoryNames[selectedCategory];
  document.title = `${categoryNames[selectedCategory]} — GameUp`;
}

let gamesLoaded = false;

function updateUrl() {
  const url = new URL(location.href);
  if (selectedSubcategory === "all") {
    url.searchParams.delete("subcategory");
  } else {
    url.searchParams.set("subcategory", selectedSubcategory);
  }
  history.replaceState(null, "", url);
}

// ---------- Подкатегории ----------

/**
 * Возвращает список подкатегорий игры.
 * Платформа разбивается на отдельные слова ("PC, PS5" -> pc и ps),
 * поэтому игра на нескольких платформах попадает во все нужные разделы.
 */
function resolveGameSubcategories(game) {
  if (game.subcategory) {
    return [String(game.subcategory).trim().toLowerCase()];
  }

  if (game.category !== "games") return [];

  const tokens = String(game.platform || "")
    .toLowerCase()
    .split(/[\s,/;|&+·]+/)
    .filter(Boolean);

  const found = new Set();
  for (const token of tokens) {
    if (["pc", "пк", "windows", "win", "steam"].includes(token)) {
      found.add("pc");
    } else if (/^(ps\d?|playstation\d?)$/.test(token)) {
      found.add("ps");
    } else if (token.startsWith("xbox")) {
      found.add("xbox");
    }
  }

  return found.size ? [...found] : ["other"];
}

function renderSubcategories() {
  subcategoriesContainer.replaceChildren();

  const list = selectedCategory ? categorySubcategories[selectedCategory] : null;
  if (!list) {
    subcategoriesContainer.hidden = true;
    return;
  }

  subcategoriesContainer.hidden = false;
  const categoryGames = getGames().filter(
    (game) => game.category === selectedCategory
  );

  for (const item of list) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "subcategory_chip";
    button.classList.toggle("is_active", selectedSubcategory === item.slug);

    const count =
      item.slug === "all"
        ? categoryGames.length
        : categoryGames.filter((game) =>
            resolveGameSubcategories(game).includes(item.slug)
          ).length;

    button.textContent = `${item.label} (${count})`;
    button.addEventListener("click", () => {
      selectedSubcategory = item.slug;
      updateUrl();
      renderSubcategories();
      refresh();
    });

    subcategoriesContainer.appendChild(button);
  }
}

// ---------- Список товаров ----------

function getVisibleGames() {
  const query = searchInput.value.trim().toLowerCase();

  return getGames().filter((game) => {
    const matchesCategory =
      !selectedCategory || game.category === selectedCategory;

    const matchesSubcategory =
      !selectedCategory ||
      !categorySubcategories[selectedCategory] ||
      selectedSubcategory === "all" ||
      resolveGameSubcategories(game).includes(selectedSubcategory);

    const matchesSearch = `${game.name} ${game.genre} ${game.platform}`
      .toLowerCase()
      .includes(query);

    return matchesCategory && matchesSubcategory && matchesSearch;
  });
}

function renderGames(items) {
  productsContainer.replaceChildren();

  if (items.length === 0) {
    catalogMessage.textContent = "Ничего не найдено";
    return;
  }

  catalogMessage.textContent = "";
  const cart = getCart();

  for (const game of items) {
    const card = document.createElement("article");
    card.className = "popular_items_card";

    const imageArea = document.createElement("div");
    imageArea.className = "card_head";

    if (game.image_url) {
      const image = document.createElement("img");
      image.className = "card_img";
      image.src = game.image_url;
      image.alt = game.name;
      image.loading = "lazy";
      // Если картинка не загрузилась — убираем её, останется значок-заглушка
      image.addEventListener("error", () => image.remove());
      imageArea.appendChild(image);
    }

    const body = document.createElement("div");
    body.className = "card_body";

    const name = document.createElement("h2");
    name.className = "card_name";
    name.textContent = game.name;

    const details = document.createElement("p");
    details.className = "new_game_genre";
    details.textContent = `${game.genre} · ${game.platform} · ${game.release_year}`;

    const price = document.createElement("p");
    price.className = "card_price";
    price.textContent =
      Number(game.price) > 0
        ? formatPrice(game.price, game.currency)
        : "Цена уточняется";

    const addButton = document.createElement("button");
    addButton.className = "card_buy";
    addButton.type = "button";
    addButton.textContent = cart.some((item) => item.game_id === game.id)
      ? "Добавить ещё"
      : "В корзину";

    addButton.addEventListener("click", async () => {
      addButton.disabled = true;
      try {
        await addToCart(game.id);
      } catch (error) {
        catalogMessage.textContent = error.message;
      } finally {
        addButton.disabled = false;
      }
    });

    const bottom = document.createElement("div");
    bottom.className = "card_bottom";
    bottom.appendChild(addButton);

    body.append(name, details, price, bottom);
    card.append(imageArea, body);
    productsContainer.appendChild(card);
  }
}

function refresh() {
  if (!gamesLoaded) return;

  const query = searchInput.value.trim();

  // Без категории и без запроса показываем только карточки категорий
  if (!selectedCategory && !query) {
    productsContainer.replaceChildren();
    catalogMessage.textContent =
      "Выберите категорию или введите название в поиске";
    return;
  }

  renderGames(getVisibleGames());
}

function updateCategoryCounts() {
  document.querySelectorAll("[data-category-count]").forEach((element) => {
    const category = element.dataset.categoryCount;
    const count = getGames().filter((game) => game.category === category).length;
    element.textContent = `${count} товаров`;
  });
}

function debounce(callback, delay) {
  let timer;
  return (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => callback(...args), delay);
  };
}

// ---------- Старт ----------

onChange(refresh);
searchInput.addEventListener("input", debounce(refresh, 150));

(async function init() {
  try {
    await loadGames();
    gamesLoaded = true;
    renderSubcategories();
    updateCategoryCounts();
    refresh();
  } catch (error) {
    catalogMessage.textContent =
      error.status === 0
        ? error.message
        : "Не удалось загрузить каталог. Попробуйте позже.";
  }
})();
