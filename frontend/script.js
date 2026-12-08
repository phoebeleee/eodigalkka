const form = document.querySelector("#place-search");
const filters = form.querySelector("fieldset");
const regionSelect = form.elements.region;
const sortSelect = form.elements.sort;
const sortNote = document.querySelector("#sort-note");
const regionMap = form.querySelector(".region-map");
const regionButtons = regionMap.querySelectorAll("[data-region]");
const searchStatus = document.querySelector("#search-status");
const results = document.querySelector("#place-results");

function showSelectedRegion() {
    for (const button of regionButtons) {
        button.setAttribute("aria-pressed", String(button.dataset.region === regionSelect.value));
    }
}

regionMap.addEventListener("click", (event) => {
    const button = event.target.closest("[data-region]");
    if (!button) return;
    regionSelect.value = button.dataset.region;
    showSelectedRegion();
});
regionSelect.addEventListener("change", showSelectedRegion);
window.addEventListener("pageshow", showSelectedRegion);
showSelectedRegion();
regionMap.hidden = false;

function showSortNote() {
    sortNote.textContent = sortSelect.selectedOptions[0].dataset.description;
}

sortSelect.addEventListener("change", showSortNote);
window.addEventListener("pageshow", showSortNote);
showSortNote();

function placeCard(place) {
    const item = document.createElement("li");
    const title = document.createElement("h2");
    const address = document.createElement("p");
    const reason = document.createElement("p");

    title.textContent = place.name;
    address.textContent = place.address || "주소 정보 없음";
    reason.className = "reason";
    reason.textContent = place.reason || "추천 이유를 불러오지 못했습니다.";
    item.append(title, address, reason);
    return item;
}

form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (filters.disabled) return;

    const query = new URLSearchParams(new FormData(form));
    const region = regionSelect.selectedOptions[0].textContent;
    const category = form.elements.category.selectedOptions[0].textContent;

    filters.disabled = true;
    results.replaceChildren();
    searchStatus.textContent = "여행지와 추천 이유를 불러오고 있습니다.";

    try {
        const response = await fetch(`${form.action}?${query}`);
        if (!response.ok) throw new Error(`HTTP ${response.status}`);

        const { items, notice } = await response.json();
        results.replaceChildren(...items.map(placeCard));
        searchStatus.textContent = items.length
            ? `${region} · ${category} 검색 결과 ${items.length}곳`
            : `${region} · ${category} 검색 결과가 없습니다. 다른 조건을 선택해 보세요.`;
        if (notice) searchStatus.textContent += ` · ${notice}`;
    } catch {
        searchStatus.textContent = "장소 정보를 불러오지 못했습니다. 잠시 뒤 다시 시도해 주세요.";
    } finally {
        filters.disabled = false;
    }
});
