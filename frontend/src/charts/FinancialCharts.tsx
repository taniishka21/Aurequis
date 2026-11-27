import React from 'react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';

const TOOLTIP_STYLE = {
  backgroundColor: '#0A0F18',
  border: '1px solid #1E293B',
  borderRadius: '6px',
  fontSize: '11px',
  color: '#E2E8F0',
};

export const PriceHistoryChart: React.FC<{
  data: Array<{ Date: string; Close: number; Volume?: number }>;
  height?: number;
}> = ({ data, height = 260 }) => (
  <div style={{ width: '100%', height }}>
    <ResponsiveContainer>
      <AreaChart data={data} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
        <defs>
          <linearGradient id="priceFill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="5%" stopColor="#10B981" stopOpacity={0.28} />
            <stop offset="95%" stopColor="#10B981" stopOpacity={0.0} />
          </linearGradient>
        </defs>
        <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
        <XAxis dataKey="Date" tick={{ fontSize: 10, fill: '#94A3B8' }} minTickGap={30} />
        <YAxis
          domain={['auto', 'auto']}
          tick={{ fontSize: 10, fill: '#94A3B8' }}
          width={56}
        />
        <Tooltip contentStyle={TOOLTIP_STYLE} />
        <Area
          type="monotone"
          dataKey="Close"
          stroke="#10B981"
          strokeWidth={1.8}
          fillOpacity={1}
          fill="url(#priceFill)"
        />
      </AreaChart>
    </ResponsiveContainer>
  </div>
);

export const EquityComparisonChart: React.FC<{
  data: Array<{ date: string; strategy_equity: number; benchmark_equity: number }>;
  height?: number;
}> = ({ data, height = 270 }) => (
  <div style={{ width: '100%', height }}>
    <ResponsiveContainer>
      <LineChart data={data} margin={{ top: 8, right: 12, left: 6, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
        <XAxis dataKey="date" tick={{ fontSize: 10, fill: '#94A3B8' }} minTickGap={30} />
        <YAxis domain={['auto', 'auto']} tick={{ fontSize: 10, fill: '#94A3B8' }} width={64} />
        <Tooltip contentStyle={TOOLTIP_STYLE} />
        <Legend wrapperStyle={{ fontSize: '11px' }} />
        <Line
          type="monotone"
          dataKey="strategy_equity"
          name="Strategy Equity"
          stroke="#10B981"
          strokeWidth={2}
          dot={false}
        />
        <Line
          type="monotone"
          dataKey="benchmark_equity"
          name="Buy & Hold Benchmark"
          stroke="#64748B"
          strokeWidth={1.5}
          strokeDasharray="4 3"
          dot={false}
        />
      </LineChart>
    </ResponsiveContainer>
  </div>
);

export const DrawdownChart: React.FC<{
  data: Array<{ date: string; drawdown: number }>;
  height?: number;
}> = ({ data, height = 200 }) => {
  const formatted = data.map((d) => ({ date: d.date, drawdownPct: Number((d.drawdown * 100).toFixed(2)) }));
  return (
    <div style={{ width: '100%', height }}>
      <ResponsiveContainer>
        <AreaChart data={formatted} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
          <XAxis dataKey="date" tick={{ fontSize: 10, fill: '#94A3B8' }} minTickGap={30} />
          <YAxis tick={{ fontSize: 10, fill: '#94A3B8' }} width={48} unit="%" />
          <Tooltip contentStyle={TOOLTIP_STYLE} />
          <ReferenceLine y={0} stroke="#475569" />
          <Area
            type="monotone"
            dataKey="drawdownPct"
            name="Drawdown %"
            stroke="#EF4444"
            fill="#EF4444"
            fillOpacity={0.22}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
};

export const VolatilityTrendChart: React.FC<{
  data: Array<{ date: string; annualized_vol: number }>;
  height?: number;
}> = ({ data, height = 200 }) => {
  const formatted = data.map((d) => ({ date: d.date, volPct: Number((d.annualized_vol * 100).toFixed(2)) }));
  return (
    <div style={{ width: '100%', height }}>
      <ResponsiveContainer>
        <LineChart data={formatted} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
          <XAxis dataKey="date" tick={{ fontSize: 10, fill: '#94A3B8' }} minTickGap={30} />
          <YAxis tick={{ fontSize: 10, fill: '#94A3B8' }} width={48} unit="%" />
          <Tooltip contentStyle={TOOLTIP_STYLE} />
          <Line
            type="monotone"
            dataKey="volPct"
            name="20d Annualized Vol %"
            stroke="#F59E0B"
            strokeWidth={1.8}
            dot={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
};

export const ShapContributionsChart: React.FC<{
  contributions: Array<{ label: string; impact: number }>;
  height?: number;
}> = ({ contributions, height = 280 }) => {
  const top = contributions.slice(0, 10);
  return (
    <div style={{ width: '100%', height }}>
      <ResponsiveContainer>
        <BarChart data={top} layout="vertical" margin={{ top: 6, right: 18, left: 10, bottom: 6 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
          <XAxis type="number" tick={{ fontSize: 10, fill: '#94A3B8' }} />
          <YAxis
            type="category"
            dataKey="label"
            width={150}
            tick={{ fontSize: 10, fill: '#CBD5E1' }}
          />
          <Tooltip contentStyle={TOOLTIP_STYLE} />
          <ReferenceLine x={0} stroke="#64748B" />
          <Bar dataKey="impact" name="Attribution Impact">
            {top.map((entry, idx) => (
              <Cell key={idx} fill={entry.impact >= 0 ? '#10B981' : '#EF4444'} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
};
