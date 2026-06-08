import Image from "next/image";
import { notFound } from "next/navigation";

import ProductList from "@/components/ProductList/ProductList";
import { getPromotionBySlug } from "@/lib/endpoints";
import styles from "./page.module.scss";

export default async function PromotionPage({ params }) {
	const { locale, slug } = await params;

	let promotion;
	try {
		promotion = await getPromotionBySlug(slug);
	} catch (error) {
		notFound();
	}

	const title =
		promotion.translations?.[locale]?.title ||
		promotion.translations?.ru?.title ||
		promotion.translations?.tk?.title ||
		"Акция";
	const description =
		promotion.translations?.[locale]?.description ||
		promotion.translations?.ru?.description ||
		promotion.translations?.tk?.description ||
		"";
	const products = promotion.products || [];

	return (
		<div className={styles.promotionPage}>
			<div className="container">
				<section className={styles.hero}>
					{promotion.image && (
						<div className={styles.image}>
							<Image
								src={promotion.image}
								alt={title}
								fill
								sizes="(max-width: 767px) 100vw, 60vw"
								style={{ objectFit: "cover" }}
								priority
							/>
						</div>
					)}

					<div className={styles.content}>
						<h1 className={styles.title}>{title}</h1>
						{description && (
							<div
								className={styles.description}
								dangerouslySetInnerHTML={{ __html: description }}
							/>
						)}
					</div>
				</section>

				<h2 className={`title ${styles.productsTitle}`}>Товары акции</h2>
				{products.length > 0 ? (
					<ProductList product={products} />
				) : (
					<p className={styles.empty}>В этой акции пока нет товаров в наличии.</p>
				)}
			</div>
		</div>
	);
}
