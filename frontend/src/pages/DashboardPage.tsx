import { useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { api, ApiError } from "../api/client";
import type { Product } from "../types";
import { formatNumber, formatRub } from "../lib/format";

export function DashboardPage() {
  const [products, setProducts] = useState<Product[]>([]);
  const [loading, setLoading] = useState(true);
  const [article, setArticle] = useState("");
  const [adding, setAdding] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<number | null>(null);

  async function load() {
    setLoading(true);
    try {
      setProducts(await api.listProducts());
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Ошибка загрузки");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function onAdd(e: FormEvent) {
    e.preventDefault();
    setError(null);
    const nm = Number(article.trim());
    if (!Number.isInteger(nm) || nm <= 0) {
      setError("Введите корректный артикул (nm_id)");
      return;
    }
    setAdding(true);
    try {
      const product = await api.addProduct(nm);
      setProducts((prev) => [product, ...prev]);
      setArticle("");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Не удалось добавить товар");
    } finally {
      setAdding(false);
    }
  }

  async function onRefresh(id: number) {
    setBusyId(id);
    setError(null);
    try {
      const updated = await api.refreshProduct(id);
      setProducts((prev) => prev.map((p) => (p.id === id ? updated : p)));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Не удалось обновить");
    } finally {
      setBusyId(null);
    }
  }

  async function onDelete(id: number) {
    if (!confirm("Убрать товар из отслеживания?")) return;
    setBusyId(id);
    try {
      await api.deleteProduct(id);
      setProducts((prev) => prev.filter((p) => p.id !== id));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Не удалось удалить");
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold">Отслеживаемые товары</h1>
          <p className="text-slate-500 text-sm">
            Добавляйте артикулы (nm_id) своих и конкурентных товаров
          </p>
        </div>
        <form onSubmit={onAdd} className="flex gap-2">
          <input
            value={article}
            onChange={(e) => setArticle(e.target.value)}
            placeholder="Артикул WB, напр. 179198634"
            inputMode="numeric"
            className="rounded-md border border-slate-300 px-3 py-2 w-56 focus:outline-none focus:ring-2 focus:ring-wb-purple"
          />
          <button
            type="submit"
            disabled={adding}
            className="rounded-md bg-wb-purple text-white px-4 py-2 font-medium hover:opacity-90 disabled:opacity-50"
          >
            {adding ? "Добавляем…" : "Добавить"}
          </button>
        </form>
      </div>

      {error && (
        <div className="text-sm text-red-600 bg-red-50 rounded-md px-3 py-2">
          {error}
        </div>
      )}

      {loading ? (
        <p className="text-slate-500">Загрузка…</p>
      ) : products.length === 0 ? (
        <div className="text-center text-slate-500 bg-white border border-dashed border-slate-300 rounded-xl py-16">
          Пока нет товаров. Добавьте первый артикул выше.
        </div>
      ) : (
        <div className="overflow-x-auto bg-white border border-slate-200 rounded-xl">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 text-slate-500 text-left">
              <tr>
                <th className="px-4 py-3 font-medium">Товар</th>
                <th className="px-4 py-3 font-medium text-right">Цена</th>
                <th className="px-4 py-3 font-medium text-right">Рейтинг</th>
                <th className="px-4 py-3 font-medium text-right">Отзывы</th>
                <th className="px-4 py-3 font-medium text-right">Остаток</th>
                <th className="px-4 py-3 font-medium text-right">Продажи/день</th>
                <th className="px-4 py-3"></th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {products.map((p) => {
                const s = p.last_snapshot;
                return (
                  <tr key={p.id} className="hover:bg-slate-50">
                    <td className="px-4 py-3">
                      <Link
                        to={`/products/${p.id}`}
                        className="font-medium text-slate-900 hover:text-wb-purple"
                      >
                        {p.name || `Артикул ${p.wb_article}`}
                      </Link>
                      <div className="text-xs text-slate-400">nm {p.wb_article}</div>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="font-medium">{formatRub(s?.sale_price)}</div>
                      {s?.price != null && s.price !== s.sale_price && (
                        <div className="text-xs text-slate-400 line-through">
                          {formatRub(s.price)}
                        </div>
                      )}
                    </td>
                    <td className="px-4 py-3 text-right">
                      {s?.rating != null ? `★ ${s.rating.toFixed(1)}` : "—"}
                    </td>
                    <td className="px-4 py-3 text-right">
                      {formatNumber(s?.reviews_count)}
                    </td>
                    <td className="px-4 py-3 text-right">
                      {formatNumber(s?.total_stock)}
                    </td>
                    <td className="px-4 py-3 text-right">
                      {formatNumber(s?.sales_by_stock ?? null, 1)}
                    </td>
                    <td className="px-4 py-3 text-right whitespace-nowrap">
                      <button
                        onClick={() => onRefresh(p.id)}
                        disabled={busyId === p.id}
                        className="text-slate-600 hover:text-wb-purple disabled:opacity-50"
                        title="Обновить сейчас"
                      >
                        ⟳
                      </button>
                      <button
                        onClick={() => onDelete(p.id)}
                        disabled={busyId === p.id}
                        className="ml-3 text-slate-400 hover:text-red-600 disabled:opacity-50"
                        title="Удалить"
                      >
                        ✕
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
