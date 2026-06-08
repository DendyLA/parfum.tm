import { getProducts } from "./endpoints";

export async function getDiscountProducts(limit = 5) {
	return getProducts({
		page: 1,
		pageSize: limit,
		on_sale: true,
		in_stock: true,
	});
}
