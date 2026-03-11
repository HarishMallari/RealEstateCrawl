"use client";

import { useEffect, useState } from "react";
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, Area, AreaChart, Legend,
} from "recharts";
import { fetchPredictions, requestForecast } from "@/lib/api";
import { formatPrice, formatChange } from "@/lib/format";

export default function PredictionsPage() {
  const [predictions, setPredictions] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  // Forecast form
  const [locality, setLocality] = useState("");
  const [area, setArea] = useState("");
  const [bhk, setBhk] = useState("2");
  const [forecastResult, setForecastResult] = useState<any>(null);
  const [forecasting, setForecasting] = useState(false);

  useEffect(() => {
    async function load() {
      try {
        const res = await fetchPredictions({ limit: 20 });
        setPredictions(res.data || []);
      } catch (err) {
        console.error(err);
      } finally {
        setLoading(false);
      }
    }
    load();
  }, []);

  const handleForecast = async () => {
    if (!locality || !area) return;
    setForecasting(true);
    try {
      const res = await requestForecast({
        locality_name: locality,
        super_built_up_area: parseFloat(area),
        bhk: parseInt(bhk),
        horizon_months: 12,
      });
      setForecastResult(res.data);
    } catch (err) {
      console.error(err);
    } finally {
      setForecasting(false);
    }
  };

  // Chart data for forecast
  const forecastChart = forecastResult?.forecasts?.map((f: any) => ({
    month: `M+${f.horizon_months}`,
    predicted: f.predicted_price,
    low: f.confidence_low,
    high: f.confidence_high,
  })) || [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Price Predictions</h1>
        <p className="text-slate-400 text-sm mt-1">
          ML-powered price forecasting with confidence intervals
        </p>
      </div>

      {/* Forecast Form */}
      <div className="card">
        <h3 className="text-lg font-semibold mb-4">Generate Forecast</h3>
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
          <div>
            <label className="block text-xs text-slate-400 mb-1">Locality</label>
            <input
              type="text"
              placeholder="e.g. Whitefield"
              value={locality}
              onChange={(e) => setLocality(e.target.value)}
              className="w-full bg-slate-700 border border-slate-600 rounded-lg px-3 py-2 text-sm text-white"
            />
          </div>
          <div>
            <label className="block text-xs text-slate-400 mb-1">Area (sqft)</label>
            <input
              type="number"
              placeholder="e.g. 1200"
              value={area}
              onChange={(e) => setArea(e.target.value)}
              className="w-full bg-slate-700 border border-slate-600 rounded-lg px-3 py-2 text-sm text-white"
            />
          </div>
          <div>
            <label className="block text-xs text-slate-400 mb-1">BHK</label>
            <select
              value={bhk}
              onChange={(e) => setBhk(e.target.value)}
              className="w-full bg-slate-700 border border-slate-600 rounded-lg px-3 py-2 text-sm text-white"
            >
              {[1, 2, 3, 4, 5].map((b) => (
                <option key={b} value={b}>{b} BHK</option>
              ))}
            </select>
          </div>
          <div className="flex items-end">
            <button
              onClick={handleForecast}
              disabled={forecasting}
              className="w-full px-4 py-2 bg-blue-600 hover:bg-blue-500 text-white rounded-lg text-sm font-medium disabled:opacity-50"
            >
              {forecasting ? "Predicting..." : "Predict Price"}
            </button>
          </div>
        </div>
      </div>

      {/* Forecast Result */}
      {forecastResult && (
        <div className="card">
          <h3 className="text-lg font-semibold mb-4">Prediction Result</h3>

          {/* Current prediction */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
            <div className="stat-card">
              <span className="stat-label">Predicted Price</span>
              <span className="stat-value text-xl">
                {formatPrice(forecastResult.predicted_price)}
              </span>
            </div>
            <div className="stat-card">
              <span className="stat-label">Confidence Range</span>
              <span className="text-sm text-slate-300">
                {formatPrice(forecastResult.confidence_low)} –{" "}
                {formatPrice(forecastResult.confidence_high)}
              </span>
            </div>
            <div className="stat-card">
              <span className="stat-label">Confidence</span>
              <span className="stat-value text-xl">
                {forecastResult.confidence_pct}%
              </span>
            </div>
            <div className="stat-card">
              <span className="stat-label">Metro Impact</span>
              <span className="stat-value text-xl">
                {forecastResult.metro_impact_score}/100
              </span>
            </div>
          </div>

          {/* Forecast chart */}
          {forecastChart.length > 0 && (
            <ResponsiveContainer width="100%" height={300}>
              <AreaChart data={forecastChart}>
                <CartesianGrid strokeDasharray="3 3" stroke="#334155" />
                <XAxis dataKey="month" stroke="#94a3b8" fontSize={11} />
                <YAxis stroke="#94a3b8" fontSize={11} />
                <Tooltip
                  contentStyle={{
                    background: "#1e293b",
                    border: "1px solid #334155",
                    borderRadius: "0.5rem",
                  }}
                  formatter={(val: number) => formatPrice(val)}
                />
                <Area
                  type="monotone"
                  dataKey="high"
                  stroke="transparent"
                  fill="#3b82f6"
                  fillOpacity={0.1}
                />
                <Area
                  type="monotone"
                  dataKey="low"
                  stroke="transparent"
                  fill="#0f172a"
                  fillOpacity={1}
                />
                <Line
                  type="monotone"
                  dataKey="predicted"
                  stroke="#10b981"
                  strokeWidth={2}
                  dot
                />
                <Legend />
              </AreaChart>
            </ResponsiveContainer>
          )}
        </div>
      )}

      {/* Recent Predictions */}
      <div className="card">
        <h3 className="text-lg font-semibold mb-4">Recent Predictions</h3>
        {loading ? (
          <div className="flex justify-center py-8">
            <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-500" />
          </div>
        ) : predictions.length === 0 ? (
          <p className="text-slate-400 text-center py-8">
            No predictions yet. Use the form above to generate one.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-slate-400 border-b border-slate-700">
                  <th className="text-left py-2 px-3">Property</th>
                  <th className="text-right py-2 px-3">Current Price</th>
                  <th className="text-right py-2 px-3">Predicted</th>
                  <th className="text-right py-2 px-3">Horizon</th>
                  <th className="text-right py-2 px-3">Confidence</th>
                </tr>
              </thead>
              <tbody>
                {predictions.map((pred: any, i: number) => (
                  <tr key={i} className="border-b border-slate-700/50">
                    <td className="py-2 px-3 text-white">
                      Property #{pred.property_id}
                    </td>
                    <td className="py-2 px-3 text-right">
                      {formatPrice(pred.current_price)}
                    </td>
                    <td className="py-2 px-3 text-right text-emerald-400">
                      {formatPrice(pred.predicted_price)}
                    </td>
                    <td className="py-2 px-3 text-right text-slate-400">
                      {pred.horizon_months}M
                    </td>
                    <td className="py-2 px-3 text-right text-slate-400">
                      {formatPrice(pred.confidence_low)} –{" "}
                      {formatPrice(pred.confidence_high)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
