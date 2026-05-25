const BASE_URL = (
    process.env.NEXT_PUBLIC_API_BASE_URL || "https://parfum.com.tm/api/v1"
).replace(/\/$/, "");

export async function apiFetch(endpoint, options = {}) {
    try {
        const res = await fetch(`${BASE_URL}${endpoint}`, {
            cache: "no-store",
            ...options,
        });
        if (!res.ok) {
            throw new Error(`Ошибка загрузки данных с ${endpoint}`);
        }
        const data = await res.json();
        return data.results || data;
    } catch (error) {
        if (error.name === 'AbortError') throw error; // пробрасываем AbortError
        console.error(`Ошибка при запросе ${endpoint}:`, error);
        throw error;
    }
}

