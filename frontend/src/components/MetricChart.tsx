import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { formatDate, formatDateTime, formatTime } from "../lib/format";

export interface ChartSeries {
  key: string;
  name: string;
  color: string;
}

interface MetricChartProps {
  title: string;
  data: Array<Record<string, number | string | null>>;
  series: ChartSeries[];
  unit?: string;
}

export function MetricChart({ title, data, series, unit }: MetricChartProps) {
  // If all points fall within ~2 days, label the axis with time so multiple
  // same-day snapshots are distinguishable instead of all reading "DD.MM".
  const times = data
    .map((d) => new Date(String(d.captured_at)).getTime())
    .filter((t) => !Number.isNaN(t));
  const spanDays =
    times.length >= 2
      ? (Math.max(...times) - Math.min(...times)) / 86_400_000
      : 0;
  const intraday = times.length >= 2 && spanDays < 2;
  const tickFormatter = (v: string) =>
    intraday ? formatTime(v) : formatDate(v);
  const labelFormatter = (v: string | number) =>
    intraday ? formatDateTime(String(v)) : formatDate(String(v));

  return (
    <div className="bg-white border border-slate-200 rounded-xl p-4">
      <h3 className="text-sm font-medium text-slate-700 mb-3">{title}</h3>
      <ResponsiveContainer width="100%" height={220}>
        <LineChart data={data} margin={{ top: 4, right: 8, left: 0, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#eef2f7" />
          <XAxis
            dataKey="captured_at"
            tickFormatter={tickFormatter}
            tick={{ fontSize: 12, fill: "#94a3b8" }}
            minTickGap={24}
          />
          <YAxis
            tick={{ fontSize: 12, fill: "#94a3b8" }}
            width={48}
            domain={["auto", "auto"]}
          />
          <Tooltip
            labelFormatter={labelFormatter}
            formatter={(value: number | string) =>
              unit ? `${value} ${unit}` : value
            }
          />
          {series.map((s) => (
            <Line
              key={s.key}
              type="monotone"
              dataKey={s.key}
              name={s.name}
              stroke={s.color}
              strokeWidth={2}
              dot={false}
              connectNulls
            />
          ))}
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
