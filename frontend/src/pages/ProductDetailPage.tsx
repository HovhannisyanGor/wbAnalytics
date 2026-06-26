import { useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, ApiError } from "../api/client";
import type { Snapshot } from "../types";
import { MetricChart } from "../components/MetricChart";
import { formatDateTime, formatNumber, formatRub } from "../lib/format";

const PERIODS = [
  { label: "7 дней", days: 7 },
  { label: "30 дней", days: 30 },
  { label: "90 дней", days: 90 },
  { label: "Всё время", days: 0 },
];

export function ProductDetailPage() {
  const { id } = useParams();
  const productId = Number(id);
  const [snapshots, setSnapshots] = useState<Snapshot[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [days, setDays] = useState(30);
  const [name, setName] = useState<string>("");
  const [article, setArticle] = useState<number | null>(null);
  const [refreshing, setRefreshing] = useState(false);

  async function load(periodDays: number) {
    setLoading(true);
    setError(null);
    try {
      const from =
        periodDays > 0
          ? new Date(Date.now() - periodDays * 86400_000).toISOString()
          : undefined;
      const data = await api.getSnapshots(productId, from);
      setSnapshots(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Ошибка загрузки");
    } finally {
      setLoading(false);
    }
  }

  // Pull product meta (name/article) from the dashboard list once.
  useEffect(() => {
    api
      .listProducts()
      .then((list) => {
        const p = list.find((x) => x.id === productId);
        if (p) {
          setName(p.name);
          setArticle(p.wb_article);
        }
      })
      .catch(() => undefined);
  }, [productId]);

  useEffect(() => {
    load(days);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [productId, days]);

  async function onRefresh() {
    setRefreshing(true);
    setError(null);
    try {
      await api.refreshProduct(productId);
      await load(days);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Не удалось обновить");
    } finally {
      setRefreshing(false);
    }
  }

  const chartData = useMemo(
    () =>
      snapshots.map((s) => ({
        captured_at: s.captured_at,
        price: s.price,
        sale_price: s.sale_price,
        reviews_count: s.reviews_count,
        rating: s.rating,
        sales_by_stock: s.sales_by_stock,
        sales_by_reviews: s.sales_by_reviews,
      })),
    [snapshots],
  );

  const latest = snapshots.length ? snapshots[snapshots.length - 1] : null;

  return (
    <div className="space-y-6">
      <div>
        <Link to="/" className="text-sm text-slate-500 hover:text-wb-purple">
          ← К списку товаров
        </Link>
      </div>

      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold">
            {name || (article ? `Артикул ${article}` : "Товар")}
          </h1>
          {article != null && (
            <a
              href={`https://www.wildberries.ru/catalog/${article}/detail.aspx`}
              target="_blank"
              rel="noreferrer"
              className="text-sm text-slate-400 hover:text-wb-purple"
            >
              nm {article} ↗
            </a>
          )}
        </div>
        <button
          onClick={onRefresh}
          disabled={refreshing}
          className="rounded-md bg-wb-purple text-white px-4 py-2 text-sm font-medium hover:opacity-90 disabled:opacity-50"
        >
          {refreshing ? "Обновляем…" : "Обновить сейчас"}
        </button>
      </div>

      {latest && (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
          <Metric label="Цена со скидкой" value={formatRub(latest.sale_price)} />
          <Metric
            label="Рейтинг"
            value={latest.rating != null ? `★ ${latest.rating.toFixed(1)}` : "—"}
          />
          <Metric label="Отзывы" value={formatNumber(latest.reviews_count)} />
          <Metric label="Остаток" value={formatNumber(latest.total_stock)} />
        </div>
      )}

      <div className="flex gap-2">
        {PERIODS.map((p) => (
          <button
            key={p.days}
            onClick={() => setDays(p.days)}
            className={`rounded-md px-3 py-1.5 text-sm border ${
              days === p.days
                ? "bg-wb-purple text-white border-wb-purple"
                : "bg-white text-slate-600 border-slate-300 hover:bg-slate-50"
            }`}
          >
            {p.label}
          </button>
        ))}
      </div>

      {error && (
        <div className="text-sm text-red-600 bg-red-50 rounded-md px-3 py-2">
          {error}
        </div>
      )}

      {loading ? (
        <p className="text-slate-500">Загрузка…</p>
      ) : snapshots.length === 0 ? (
        <p className="text-slate-500">Нет данных за выбранный период.</p>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <MetricChart
            title="Цена, ₽"
            data={chartData}
            series={[
              { key: "sale_price", name: "Со скидкой", color: "#cb11ab" },
              { key: "price", name: "Без скидки", color: "#94a3b8" },
            ]}
            unit="₽"
          />
          <MetricChart
            title="Количество отзывов"
            data={chartData}
            series={[{ key: "reviews_count", name: "Отзывы", color: "#2563eb" }]}
          />
          <MetricChart
            title="Оценка продаж в день"
            data={chartData}
            series={[
              { key: "sales_by_stock", name: "По остаткам", color: "#16a34a" },
              { key: "sales_by_reviews", name: "По отзывам", color: "#f59e0b" },
            ]}
            unit="шт/день"
          />
          <MetricChart
            title="Рейтинг"
            data={chartData}
            series={[{ key: "rating", name: "Рейтинг", color: "#db2777" }]}
          />
        </div>
      )}

      {latest && (
        <p className="text-xs text-slate-400">
          Последнее обновление: {formatDateTime(latest.captured_at)}
        </p>
      )}
    </div>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div className="bg-white border border-slate-200 rounded-xl px-4 py-3">
      <div className="text-xs text-slate-500">{label}</div>
      <div className="text-lg font-semibold">{value}</div>
    </div>
  );
}
