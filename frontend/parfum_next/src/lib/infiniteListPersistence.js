const MAX_SAVED_PRODUCTS = 250;
const MAX_STATE_AGE = 60 * 60 * 1000;
const RESTORE_ATTEMPTS = 90;
const RESTORE_HEADER_OFFSET = 90;

function compactTranslations(translations = {}) {
	return Object.fromEntries(
		Object.entries(translations).map(([locale, translation]) => [
			locale,
			{ name: translation?.name },
		])
	);
}

export function compactProduct(product) {
	return {
		id: product.id,
		slug: product.slug,
		title: product.title,
		name: product.name,
		translations: compactTranslations(product.translations),
		category: product.category
			? {
				id: product.category.id,
				name: product.category.name,
				slug: product.category.slug,
				translations: compactTranslations(product.category.translations),
			}
			: null,
		price: product.price,
		discount_price: product.discount_price,
		image: product.image,
		count: product.count,
		variations: Array.isArray(product.variations)
			? product.variations.map(variation => ({ id: variation.id }))
			: [],
	};
}

export function readInfiniteListState(storageKey) {
	if (typeof window === "undefined" || !storageKey) return null;

	try {
		const saved = JSON.parse(sessionStorage.getItem(storageKey) || "null");
		if (!saved?.savedAt || Date.now() - saved.savedAt > MAX_STATE_AGE) return null;
		if (!Array.isArray(saved.products)) return null;
		return saved;
	} catch {
		return null;
	}
}

export function writeInfiniteListState(storageKey, state) {
	if (typeof window === "undefined" || !storageKey) return;

	try {
		sessionStorage.setItem(storageKey, JSON.stringify({
			...state,
			products: (state.products || [])
				.slice(0, MAX_SAVED_PRODUCTS)
				.map(compactProduct),
			savedAt: Date.now(),
		}));
	} catch {
		return;
	}
}

function getProductCardSelector(productId) {
	if (productId === undefined || productId === null) return null;

	const id = String(productId).replace(/\\/g, "\\\\").replace(/"/g, '\\"');
	return `[data-product-card-id="${id}"]`;
}

function jumpTo(top) {
	const htmlStyle = document.documentElement.style;
	const bodyStyle = document.body.style;
	const previousHtmlScrollBehavior = htmlStyle.scrollBehavior;
	const previousBodyScrollBehavior = bodyStyle.scrollBehavior;

	htmlStyle.scrollBehavior = "auto";
	bodyStyle.scrollBehavior = "auto";
	window.scrollTo({ top: Math.max(0, top), left: 0, behavior: "auto" });
	htmlStyle.scrollBehavior = previousHtmlScrollBehavior;
	bodyStyle.scrollBehavior = previousBodyScrollBehavior;
}

export function restoreInfiniteListPosition({ productId, scrollY } = {}, onDone) {
	if (!productId && !scrollY) return () => {};

	let attempts = 0;
	let productHits = 0;
	let animationFrame = 0;

	const restore = () => {
		attempts += 1;
		const selector = getProductCardSelector(productId);
		const productCard = selector ? document.querySelector(selector) : null;

		if (productCard) {
			productHits += 1;
			const top = productCard.getBoundingClientRect().top
				+ window.scrollY
				- RESTORE_HEADER_OFFSET;

			jumpTo(top);

			if (productHits >= 6) {
				onDone?.();
				return;
			}
		} else if (scrollY) {
			jumpTo(scrollY);
		}

		if (
			attempts < RESTORE_ATTEMPTS &&
			(productId && !productCard || productCard && productHits < 6)
		) {
			animationFrame = requestAnimationFrame(restore);
			return;
		}

		onDone?.();
	};

	animationFrame = requestAnimationFrame(restore);
	return () => cancelAnimationFrame(animationFrame);
}

export function restoreScrollPosition(scrollY, onDone) {
	return restoreInfiniteListPosition({ scrollY }, onDone);
}
