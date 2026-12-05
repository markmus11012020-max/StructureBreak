import { useEffect, useRef } from "react";
import {
  ColorType,
  CrosshairMode,
  createChart,
  type IChartApi,
  type IPriceLine,
  type ISeriesApi,
  type UTCTimestamp,
} from "lightweight-charts";
import type { Candle, PaperPosition, Zone } from "./types";

interface ChartProps {
  candles: Candle[];
  zones: Zone[];
  position?: PaperPosition | null;
  resetKey?: string;
}

export default function Chart({ candles, zones, position, resetKey = "" }: ChartProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const candleSeriesRef = useRef<ISeriesApi<"Candlestick"> | null>(null);
  const volumeSeriesRef = useRef<ISeriesApi<"Histogram"> | null>(null);
  const priceLinesRef = useRef<IPriceLine[]>([]);
  const positionLinesRef = useRef<IPriceLine[]>([]);
  const lastResetKeyRef = useRef<string | null>(null);
  const hasDataRef = useRef(false);

  useEffect(() => {
    if (!containerRef.current) return;

    const chart = createChart(containerRef.current, {
      layout: {
        background: { type: ColorType.Solid, color: "#0a0f16" },
        textColor: "#7f91ab",
        fontFamily: "Inter, system-ui, sans-serif",
        fontSize: 11,
      },
      grid: {
        vertLines: { color: "rgba(38, 53, 75, 0.45)" },
        horzLines: { color: "rgba(38, 53, 75, 0.45)" },
      },
      crosshair: {
        mode: CrosshairMode.Normal,
        vertLine: { color: "#35c2e8", width: 1, style: 2, labelBackgroundColor: "#123040" },
        horzLine: { color: "#35c2e8", width: 1, style: 2, labelBackgroundColor: "#123040" },
      },
      rightPriceScale: {
        borderColor: "#1c2738",
        scaleMargins: { top: 0.08, bottom: 0.24 },
      },
      timeScale: {
        borderColor: "#1c2738",
        timeVisible: true,
        secondsVisible: false,
        rightOffset: 12,
      },
      handleScroll: { mouseWheel: true, pressedMouseMove: true },
      handleScale: { mouseWheel: true, pinch: true },
    });

    const candleSeries = chart.addCandlestickSeries({
      upColor: "#19c37d",
      downColor: "#ff5c5c",
      borderUpColor: "#19c37d",
      borderDownColor: "#ff5c5c",
      wickUpColor: "#19c37d",
      wickDownColor: "#ff5c5c",
      priceLineVisible: true,
      lastValueVisible: true,
    });

    const volumeSeries = chart.addHistogramSeries({
      priceFormat: { type: "volume" },
      priceScaleId: "",
    });
    volumeSeries.priceScale().applyOptions({
      scaleMargins: { top: 0.82, bottom: 0 },
    });

    chartRef.current = chart;
    candleSeriesRef.current = candleSeries;
    volumeSeriesRef.current = volumeSeries;

    const observer = new ResizeObserver(() => {
      if (!containerRef.current) return;
      chart.applyOptions({
        width: containerRef.current.clientWidth,
        height: containerRef.current.clientHeight,
      });
    });
    observer.observe(containerRef.current);

    return () => {
      observer.disconnect();
      chart.remove();
      chartRef.current = null;
      candleSeriesRef.current = null;
      volumeSeriesRef.current = null;
      priceLinesRef.current = [];
      positionLinesRef.current = [];
    };
  }, []);

  useEffect(() => {
    if (!candleSeriesRef.current || !volumeSeriesRef.current) return;
    const candleData = candles.map((candle) => ({
      time: candle.time as UTCTimestamp,
      open: candle.open,
      high: candle.high,
      low: candle.low,
      close: candle.close,
    }));
    const volumeData = candles.map((candle) => ({
      time: candle.time as UTCTimestamp,
      value: candle.volume,
      color: candle.close >= candle.open ? "rgba(25,195,125,0.35)" : "rgba(255,92,92,0.35)",
    }));
    if (candleData.length === 0) {
      hasDataRef.current = false;
      lastResetKeyRef.current = null;
    }
    const shouldFit =
      candleData.length > 0 &&
      (!hasDataRef.current || lastResetKeyRef.current !== resetKey);
    candleSeriesRef.current.setData(candleData);
    volumeSeriesRef.current.setData(volumeData);
    if (shouldFit) {
      chartRef.current?.timeScale().fitContent();
      hasDataRef.current = true;
      lastResetKeyRef.current = resetKey;
    }
  }, [candles, resetKey]);

  useEffect(() => {
    const series = candleSeriesRef.current;
    if (!series) return;
    for (const line of priceLinesRef.current) {
      series.removePriceLine(line);
    }
    priceLinesRef.current = [];

    const zone = zones.at(-1);
    if (!zone) return;
    const lines = [
      { price: zone.profile.poc, color: "rgba(245,184,61,0.75)", title: "POC" },
      { price: zone.profile.vah, color: "rgba(53,194,232,0.65)", title: "VAH" },
      { price: zone.profile.val, color: "rgba(53,194,232,0.65)", title: "VAL" },
    ];
    priceLinesRef.current = lines.map((line) =>
      series.createPriceLine({
        price: line.price,
        color: line.color,
        lineWidth: 1,
        lineStyle: 1,
        axisLabelVisible: true,
        title: line.title,
      }),
    );
  }, [zones]);

  useEffect(() => {
    const series = candleSeriesRef.current;
    if (!series) return;
    for (const line of positionLinesRef.current) {
      series.removePriceLine(line);
    }
    positionLinesRef.current = [];
    if (!position) return;

    const levels = [
      { price: position.entry_price, color: "rgba(232,238,247,0.75)", title: "ENTRY" },
      { price: position.stop_price, color: "rgba(255,92,92,0.75)", title: "SL" },
      { price: position.take_profit, color: "rgba(25,195,125,0.75)", title: "TP" },
      { price: position.liquidation_price, color: "rgba(245,184,61,0.75)", title: "LIQ" },
    ].filter((line) => line.price > 0);
    positionLinesRef.current = levels.map((line) =>
      series.createPriceLine({
        price: line.price,
        color: line.color,
        lineWidth: 1,
        lineStyle: 1,
        axisLabelVisible: true,
        title: line.title,
      }),
    );
  }, [position]);

  return (
    <div className="chart-wrap">
      <div ref={containerRef} className="chart-container" />
      {candles.length === 0 && <div className="chart-empty">Загрузка данных…</div>}
    </div>
  );
}
