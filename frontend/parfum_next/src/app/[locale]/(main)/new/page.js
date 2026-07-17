import InfiniteProductList from "@/components/InfinityProductList/InfinityProductList";
import styles from "./page.module.scss";

import ruMessages from "@/messages/home/ru.json";
import tkMessages from "@/messages/home/tk.json";

export default async function NewProductsPage({ params }) {
	const { locale } = await params;
	const messages = locale === "tk" ? tkMessages : ruMessages;

	return (
		<div className={styles.newPage}>
			<div className="container">
				<h1 className={`title ${styles.title}`}>{messages.new}</h1>
				<InfiniteProductList
					filters={{
						is_new: true,
						in_stock: true,
					}}
				/>
			</div>
		</div>
	);
}
