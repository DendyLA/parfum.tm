const BASE_URL = (
    process.env.NEXT_PUBLIC_API_BASE_URL || "https://parfum.com.tm/api/v1"
).replace(/\/$/, "");

export async function apiFetch(endpoint, options = {}) {
    try {
        const { preserveEnvelope = false, ...fetchOptions } = options;
        const res = await fetch(`${BASE_URL}${endpoint}`, {
            cache: "no-store",
            ...fetchOptions,
        });
        if (!res.ok) {
            const error = new Error(`Ошибка загрузки данных с ${endpoint} (HTTP ${res.status})`);
            error.data = await res.json().catch(() => null);
            throw error;
        }
        const data = await res.json();
        return preserveEnvelope ? data : data.results || data;
    } catch (error) {
        if (error.name === 'AbortError') throw error; // пробрасываем AbortError
        console.error(`Ошибка при запросе ${endpoint}:`, error);
        throw error;
    }
}

