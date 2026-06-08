import InfiniteProductList from "@/components/InfinityProductList/InfinityProductList";
import styles from "./page.module.scss";

import ruMessages from "@/messages/sale/ru.json";
import tkMessages from "@/messages/sale/tk.json";

export default async function SalePage({ params, searchParams }) {
  const { locale } = await params;
  const query = await searchParams;
  const messages = locale === "tk" ? tkMessages : ruMessages;

  const filters = {
    category: query?.category,
    has_discount: query?.has_discount === "true" ? true : undefined,
    on_sale: query?.has_discount === "true" ? undefined : true,
    in_stock: true,
  };

  return (
    <div className={styles.salePage}>
      <div className="container">
        <h1 className={styles.title}>{messages.title}</h1>
        <p className={styles.description}>{messages.description}</p>

        <InfiniteProductList filters={filters} />
      </div>
    </div>
  );
}
