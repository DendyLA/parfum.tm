import ProductList from "@/components/ProductList/ProductList";
import Link from "next/link";
import styles from "./ProductSection.module.scss";

export default function ProductSection({ title, products, viewAllHref, viewAllLabel }) {
    if (!products || products.length === 0) return null;

    return (
        <section className="section_padd">
            <div className="container">
                <div className={styles.header}>
                    <h4 className={`title ${styles.title}`}>{title}</h4>
                    {viewAllHref && viewAllLabel && (
                        <Link href={viewAllHref} className={styles.viewAll}>
                            {viewAllLabel}
                        </Link>
                    )}
                </div>
                <ProductList product={products} />
            </div>
        </section>
    );
}
