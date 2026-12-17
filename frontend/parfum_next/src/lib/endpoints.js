import { apiFetch } from "./api";





/**
 * Получить список товаров
 */
export async function getProducts({
	page = 1,
	pageSize = 10,
	category, // <- сюда передаём айди категории
	min_price,
	max_price,
	has_discount,
	is_new,
	ordering,
	is_recommended,
	in_stock, // <- новый параметр для фильтрации по count
	on_sale,
	} = {}) {
	const params = new URLSearchParams();

	params.append("page", page);
	params.append("page_size", pageSize);

	if (category !== undefined && category !== null) {
		params.append("category", category);
	}
	if (ordering) params.append("ordering", ordering);
	if (min_price !== undefined) params.append("min_price", min_price);
	if (max_price !== undefined) params.append("max_price", max_price);
	if (has_discount !== undefined) params.append("has_discount", has_discount);
	if (is_new !== undefined) params.append("is_new", is_new);
	if (is_recommended !== undefined && is_recommended !== null) {
		params.append("is_recommended", is_recommended);
	}
	if (in_stock !== undefined) {
		// true → только товары с count > 0
		// false → только товары с count = 0
		params.append("in_stock", in_stock);
	}
	if (on_sale !== undefined) {
		// true → только акционные товары
		params.append("on_sale", on_sale);
	}

	try {
		return await apiFetch(`/products/?${params.toString()}`);
	} catch (err) {
		if (err.message.includes("404")) return [];
		throw err;
	}
}

/**
 * Получить список товаров по бренду
 */
export async function getProductsByBrand({
	brandId,
	page = 1,
	pageSize = 5,
	ordering,
	min_price,
	max_price,
	has_discount,
	in_stock, // <- новый параметр для фильтрации по count
	} = {}) {
	console.log(">>> getProductsByBrand вызван, brandId:", brandId);
	const params = new URLSearchParams();

	params.append("page", page);
	params.append("page_size", pageSize);
	params.append("brand", brandId); // <-- тут ID, не slug

	if (ordering) params.append("ordering", ordering);
	if (min_price !== undefined) params.append("min_price", min_price);
	if (max_price !== undefined) params.append("max_price", max_price);
	if (has_discount !== undefined) params.append("has_discount", has_discount);
	if (in_stock !== undefined) params.append("in_stock", in_stock);

	try {
		return await apiFetch(`/products/?${params.toString()}`);
	} catch (err) {
		if (err.message.includes("404")) return [];
		throw err;
	}
}

/**
 * Получить один товар по slug
 */
export async function getProductBySlug(slug, { in_stock } = {}) {
	if (!slug) throw new Error("Slug не указан");

	const params = new URLSearchParams();
	if (in_stock !== undefined) params.append("in_stock", in_stock);

	try {
		const data = await apiFetch(`/products/${slug}/?${params.toString()}`);
		return data;
	} catch (err) {
		throw new Error(`Продукт с slug="${slug}" не найден: ${err.message}`);
	}
}

/**
 * Получить один товар по ID
 */
export async function getProductById(id, { in_stock } = {}) {
	const params = new URLSearchParams();
	if (in_stock !== undefined) params.append("in_stock", in_stock);

	return await apiFetch(`/products/${id}/?${params.toString()}`);
}

/**
 * Остальные функции оставляем без изменений
 */

export async function getCompanies({ page = 1, pageSize = 10 } = {}) {
  	return await apiFetch(`/brands/?page=${page}&page_size=${pageSize}`);
}

export async function getBrandBySlug(slug) {
	if (!slug) throw new Error("Slug не указан");

	try {
		const data = await apiFetch(`/brands/${slug}/`);
		return data;
	} catch (err) {
		throw new Error(`Бренд с slug="${slug}" не найден: ${err.message}`);
	}
}

export async function getCategories({ page = 1, pageSize = 20, includePagination = false } = {}) {
	let url = `/categories/?page=${page}&page_size=${pageSize}`;
	return await apiFetch(url, { preserveEnvelope: includePagination });
}

export async function getCategoryById(id) {
  	return await apiFetch(`/categories/${id}/`);
}

export async function getCategoryProducts(categoryId, params = {}) {
  	return await getProducts({ ...params, category: categoryId });
}

export async function getCategoryTree(id) {
	return await apiFetch(`/categories/${id}/tree/`);
}

export async function getCategoryBySlug(slug) {
	const params = new URLSearchParams();
	params.append("slug", slug);

	const data = await apiFetch(`/categories/?${params.toString()}`);

	if (data && data.length > 0) return data[0];
	throw new Error(`Категория с slug="${slug}" не найдена`);
}

export async function getPromotions({ page = 1, pageSize = 10 } = {}) {
	const params = new URLSearchParams();
	params.append("page", page);
	params.append("page_size", pageSize);
	params.append("active", "true");

	return await apiFetch(`/promotions/?${params.toString()}`);
}

export async function getPromotionBySlug(slug) {
	if (!slug) throw new Error("Promotion slug is required");
	return await apiFetch(`/promotions/by-slug/${slug}/`);
}


/**
 * Поиск по товарам, категориям и брендам
 * query — строка поиска
 * limit — число результатов для попапа (по умолчанию 3)
 */


export async function searchProducts(query, limit = 3, full = false) {
    if (!query) return { products: [], categories: [], brands: [] };
    const params = new URLSearchParams();
    params.append("search", query);
    params.append("limit", limit);
    const endpoint = full ? "/products/search/full" : "/products/search/";
    const data = await apiFetch(`${endpoint}?${params.toString()}`);
    return {
        products: data.products || [],
        categories: data.categories || [],
        brands: data.brands || [],
    };
}



/**
 * Создание заказа
 * @param {Object} param0
 * @param {string} param0.first_name - Имя клиента
 * @param {string} param0.phone - Телефон клиента
 * @param {string} param0.address - Адрес клиента
 * @param {string} [param0.comment] - Комментарий
 * @param {Array} param0.items - Массив товаров из localStorage
 * @param {number} param0.total_price - Общая сумма
 */
export async function createOrder({
  first_name,
  phone,
  address,
  comment = "",
  items = [],
  total_price,
}) {
  if (!first_name || !phone || !address) {
    throw new Error("Имя, адрес и телефон обязательны");
  }

  if (!items.length) {
    throw new Error("Корзина пуста");
  }

	const body = {
		first_name,
		phone,
		address,
		comment,
		total_price: total_price.toString(), // для DecimalField
		items: items.map(item => ({
			product_id: item.product_id,
			variation_id: item.variation_id || null,
			quantity: item.quantity,
		})),
	};


  return await apiFetch("/orders/create/", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "Accept": "application/json",
    },
    body: JSON.stringify(body),
  });
}

export async function checkCartAvailability(items) {
  return apiFetch("/cart/availability/", {
    method: "POST",
    headers: { "Content-Type": "application/json", "Accept": "application/json" },
    body: JSON.stringify({
      items: items.map(item => ({
        product_id: item.product_id,
        variation_id: item.variation_id || null,
        quantity: item.quantity,
      })),
    }),
  });
}




//meta DATA

// Получаем все продукты
export async function getAllProductSlugs() {
  let page = 1;
  let slugs = [];
  let hasMore = true;

  while (hasMore) {
    const res = await getProducts({ page, pageSize: 100 }); // адаптируй pageSize
    if (!res || res.length === 0) {
      hasMore = false;
    } else {
      slugs.push(...res.map(p => p.slug));
      page++;
    }
  }

  return slugs;
}

// Получаем все категории
export async function getAllCategorySlugs() {
  const tree = await getCategories({ pageSize: 1000 });
  const slugs = [];

  const flatten = node => {
    if (node.slug) slugs.push(node.slug);
    if (node.children) node.children.forEach(flatten);
  };

  tree.forEach(flatten);
  return slugs;
}

// Получаем все бренды
export async function getAllBrandSlugs() {
  const res = await getCompanies({ pageSize: 1000 });
  return res.map(b => b.slug);
}
