import "@/styles/global.scss";
import Header from "@/components/Header/Header";
import Footer from "@/components/Footer/Footer";
import MobileNav from "@/components/mobileNav/MobileNav";
import FloatingActions from "@/components/FloatingActions/FloatingActions";
import RouteLoader from "../../loading";
import { LocaleProvider } from "@/context/LocaleContext";
import { NavigationHistoryProvider } from "@/context/NavigationHistoryContext";
import ScrollToTop from "@/components/ScrollTop/ScrollTop";
import ToTop from "@/components/ToTop/ToTop";
import Script from "next/script";

import ruMeta from "@/messages/meta/ru.json";
import tkMeta from "@/messages/meta/tk.json";

export async function generateMetadata({ params }) {
	const { locale } = await params;

	const meta = locale === "tk" ? tkMeta.layout : ruMeta.layout;

	return {
		metadataBase: new URL("https://parfum.com.tm"),

		title: {
			default: meta.title,
			template: "%s | Parfum TM",
		},

		description: meta.description,

		viewport: {
			width: "device-width",
			initialScale: 1,
			viewportFit: "cover",
		},

		robots: {
			index: true,
			follow: true,
		},

		openGraph: {
			type: "website",
			siteName: "Parfum TM",
			title: meta.title,
			description: meta.description,
		},

		icons: {
			icon: "/favicons/favicon.ico",
			apple: "/favicons/apple-touch-icon.png",
		},
	};
}

export default async function LocaleLayout({ children, params }) {
	const { locale } = await params;

	return (
		<html lang={locale}>
			<body>
				<Script
					src="https://www.googletagmanager.com/gtag/js?id=G-8Z1KGFWG5K"
					strategy="afterInteractive"
				/>
				<Script id="google-analytics" strategy="afterInteractive">
					{`
						window.dataLayer = window.dataLayer || [];
						function gtag(){dataLayer.push(arguments);}
						gtag('js', new Date());
						gtag('config', 'G-8Z1KGFWG5K');
					`}
				</Script>
				<LocaleProvider>
					<NavigationHistoryProvider>
						<ToTop />
						<Header />
						<RouteLoader />

						<main>{children}</main>

						<Footer />
						<FloatingActions />
						<MobileNav />
						<ScrollToTop />
					</NavigationHistoryProvider>
				</LocaleProvider>
			</body>
		</html>
	);
}
