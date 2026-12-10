// HSC Borsa Analiz - Chart Widgets
// Reusable chart components for the mobile app
import 'dart:async';
import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:fl_chart/fl_chart.dart';

import 'chart_service.dart';

/// Main candlestick chart widget
class CandlestickChartWidget extends StatefulWidget {
  final String symbol;
  final ChartTimeframe timeframe;
  final Set<String> visibleIndicators;
  final Function(ChartTimeframe) onTimeframeChanged;
  final Function(Set<String>) onIndicatorsChanged;

  const CandlestickChartWidget({
    super.key,
    required this.symbol,
    required this.timeframe,
    required this.visibleIndicators,
    required this.onTimeframeChanged,
    required this.onIndicatorsChanged,
  });

  @override
  State<CandlestickChartWidget> createState() => _CandlestickChartWidgetState();
}

class _CandlestickChartWidgetState extends State<CandlestickChartWidget> {
  final ChartService _chartService = ChartService();
  late StreamSubscription<ChartUpdate> _subscription;
  List<ChartPoint> _data = [];
  Map<String, IndicatorData> _indicators = {};
  bool _loading = true;

  @override
  void initState() {
    super.initState();
    _loadData();
    _subscription = _chartService.updates.listen((update) {
      if (update.symbol == widget.symbol || update.timeframe != null) {
        _loadData();
      }
    });
  }

  Future<void> _loadData() async {
    setState(() => _loading = true);
    _data = _chartService.getData(widget.symbol, limit: 500);
    _indicators = _chartService.getIndicators(widget.symbol);
    setState(() => _loading = false);
  }

  @override
  void dispose() {
    _subscription.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    if (_loading) {
      return const Center(child: CircularProgressIndicator());
    }

    if (_data.isEmpty) {
      return Center(
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Icon(Icons.candlestick_chart, size: 64, color: Colors.grey[400]),
            const SizedBox(height: 16),
            Text('Veri yok - $widget.symbol',
                style: TextStyle(fontSize: 16, color: Colors.grey[600])),
            const SizedBox(height: 8),
            Text('Bağlantı bekleniyor...',
                style: TextStyle(color: Colors.grey[500])),
          ],
        ),
      );
    }

    return Column(
      children: [
        // Timeframe selector
        _buildTimeframeSelector(),

        // Indicator toggles
        _buildIndicatorToggles(),

        // Main chart
        Expanded(
          child: _buildChart(),
        ),

        // Volume chart
        _buildVolumeChart(),
      ],
    );
  }

  Widget _buildTimeframeSelector() {
    return SingleChildScrollView(
      scrollDirection: Axis.horizontal,
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
      child: Row(
        children: ChartTimeframe.values.map((tf) {
          final selected = tf == widget.timeframe;
          return Padding(
            padding: const EdgeInsets.only(right: 8),
            child: FilterChip(
              label: Text(tf.label),
              selected: selected,
              onSelected: (_) => widget.onTimeframeChanged(tf),
              selectedColor: Theme.of(context).colorScheme.primaryContainer,
              labelStyle: TextStyle(
                color: selected
                    ? Theme.of(context).colorScheme.onPrimaryContainer
                    : null,
                fontWeight: selected ? FontWeight.bold : FontWeight.normal,
              ),
            ),
          );
        }).toList(),
      ),
    );
  }

  Widget _buildIndicatorToggles() {
    final availableIndicators =
        _indicators.keys.where((k) => !k.contains('VOL')).toList();

    if (availableIndicators.isEmpty) return const SizedBox.shrink();

    return SingleChildScrollView(
      scrollDirection: Axis.horizontal,
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 4),
      child: Row(
        children: availableIndicators.map((name) {
          final indicator = _indicators[name]!;
          final visible = widget.visibleIndicators.contains(name);
          return Padding(
            padding: const EdgeInsets.only(right: 8),
            child: FilterChip(
              avatar: CircleAvatar(
                radius: 6,
                backgroundColor: indicator.color,
              ),
              label: Text(name),
              selected: visible,
              onSelected: (selected) {
                final newSet = Set<String>.from(widget.visibleIndicators);
                if (selected) {
                  newSet.add(name);
                } else {
                  newSet.remove(name);
                }
                widget.onIndicatorsChanged(newSet);
              },
              selectedColor: indicator.color.withValues(alpha: 0.2),
              checkmarkColor: indicator.color,
            ),
          );
        }).toList(),
      ),
    );
  }

  Widget _buildChart() {
    if (_data.isEmpty) {
      return const Center(child: Text('Veri yok'));
    }
    final maxY = _data.map((p) => p.high).reduce(math.max) * 1.005;
    String fmt(DateTime t) =>
        '${t.hour.toString().padLeft(2, '0')}:${t.minute.toString().padLeft(2, '0')}';
    return Padding(
      padding: const EdgeInsets.all(12),
      child: Column(
        children: [
          Expanded(
            child: CustomPaint(
              painter: CandleChartPainter(
                data: _data,
                indicators: _indicators,
                visibleIndicators: widget.visibleIndicators,
              ),
              child: const SizedBox.expand(),
            ),
          ),
          const SizedBox(height: 4),
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text(fmt(_data.first.time),
                  style: const TextStyle(fontSize: 10, color: Colors.grey)),
              Text('max ${maxY.toStringAsFixed(2)}',
                  style: const TextStyle(fontSize: 10, color: Colors.grey)),
              Text(fmt(_data.last.time),
                  style: const TextStyle(fontSize: 10, color: Colors.grey)),
            ],
          ),
        ],
      ),
    );
  }

  Widget _buildVolumeChart() {
    final volumeData = _data.asMap().entries.map((entry) {
      final i = entry.key.toDouble();
      final p = entry.value;
      final isGreen = p.close >= p.open;
      return BarChartGroupData(
        x: i.toInt(),
        barRods: [
          BarChartRodData(
            toY: p.volume,
            color: isGreen
                ? Colors.green.withValues(alpha: 0.7)
                : Colors.red.withValues(alpha: 0.7),
            width: 4,
            borderRadius: BorderRadius.zero,
          ),
        ],
      );
    }).toList();

    return SizedBox(
      height: 80,
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 12),
        child: BarChart(
          BarChartData(
            barGroups: volumeData,
            gridData: FlGridData(show: false),
            titlesData: FlTitlesData(
              show: true,
              bottomTitles: AxisTitles(
                sideTitles: SideTitles(
                  showTitles: true,
                  reservedSize: 20,
                  interval: (_data.length / 5).ceilToDouble(),
                  getTitlesWidget: (value, meta) {
                    if (value.toInt() >= 0 && value.toInt() < _data.length) {
                      final time = _data[value.toInt()].time;
                      return SideTitleWidget(
                        axisSide: meta.axisSide,
                        child: Text(
                          '${time.hour.toString().padLeft(2, '0')}:${time.minute.toString().padLeft(2, '0')}',
                          style:
                              const TextStyle(fontSize: 8, color: Colors.grey),
                        ),
                      );
                    }
                    return const SizedBox.shrink();
                  },
                ),
              ),
              leftTitles: AxisTitles(
                  sideTitles: SideTitles(showTitles: true, reservedSize: 40)),
              rightTitles:
                  AxisTitles(sideTitles: SideTitles(showTitles: false)),
              topTitles: AxisTitles(sideTitles: SideTitles(showTitles: false)),
            ),
            borderData: FlBorderData(show: false),
            maxY: _data.map((p) => p.volume).reduce(math.max) * 1.2,
          ),
          swapAnimationDuration: const Duration(milliseconds: 300),
        ),
      ),
    );
  }
}

/// Indicator panel widget (RSI, MACD, etc.)
class IndicatorPanelWidget extends StatelessWidget {
  final String symbol;
  final List<String> indicators;

  const IndicatorPanelWidget({
    super.key,
    required this.symbol,
    required this.indicators,
  });

  @override
  Widget build(BuildContext context) {
    final chartService = ChartService();
    final indicatorData = chartService.getIndicators(symbol);

    final panels = <Widget>[];

    if (indicators.contains('RSI') && indicatorData.containsKey('RSI')) {
      panels.add(_buildRSIPanel(indicatorData['RSI']!));
    }

    if (indicators.contains('MACD') && indicatorData.containsKey('MACD')) {
      panels.add(_buildMACDPanel(
        indicatorData['MACD']!,
        indicatorData['MACD_SIGNAL']!,
        indicatorData['MACD_HIST']!,
      ));
    }

    return Column(
      children: panels
          .map((p) => Padding(
                padding: const EdgeInsets.only(bottom: 12),
                child: SizedBox(height: 120, child: p),
              ))
          .toList(),
    );
  }

  Widget _buildRSIPanel(IndicatorData rsi) {
    return _buildLineChart(
      title: 'RSI (14)',
      spots: rsi.points,
      color: rsi.color,
      minY: 0,
      maxY: 100,
      horizontalLines: [30, 70],
      horizontalLineColor: Colors.red.withValues(alpha: 0.3),
    );
  }

  Widget _buildMACDPanel(
      IndicatorData macd, IndicatorData signal, IndicatorData hist) {
    return Column(
      children: [
        // MACD lines
        Expanded(
          child: _buildLineChart(
            title: 'MACD',
            spots: macd.points,
            color: macd.color,
            extraLines: [
              LineChartBarData(
                spots: signal.points,
                isCurved: true,
                color: signal.color,
                barWidth: 1.5,
                dotData: FlDotData(show: false),
              ),
            ],
          ),
        ),
        // Histogram
        SizedBox(
          height: 60,
          child: _buildHistogram(hist.points),
        ),
      ],
    );
  }

  Widget _buildLineChart({
    required String title,
    required List<FlSpot> spots,
    required Color color,
    double minY = 0,
    double maxY = 100,
    List<double> horizontalLines = const [],
    Color horizontalLineColor = Colors.grey,
    List<LineChartBarData> extraLines = const [],
  }) {
    return Padding(
      padding: const EdgeInsets.all(8),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(title,
              style:
                  const TextStyle(fontSize: 12, fontWeight: FontWeight.bold)),
          Expanded(
            child: LineChart(
              LineChartData(
                lineBarsData: [
                  LineChartBarData(
                    spots: spots,
                    isCurved: true,
                    color: color,
                    barWidth: 2,
                    dotData: FlDotData(show: false),
                  ),
                  ...extraLines,
                ],
                minY: minY,
                maxY: maxY,
                gridData: FlGridData(
                  show: true,
                  drawHorizontalLine: true,
                  horizontalInterval: (maxY - minY) / 4,
                  getDrawingHorizontalLine: (value) {
                    if (horizontalLines.contains(value)) {
                      return FlLine(
                          color: horizontalLineColor,
                          strokeWidth: 1,
                          dashArray: [5, 5]);
                    }
                    return FlLine(
                        color: Colors.grey.withValues(alpha: 0.2),
                        strokeWidth: 0.5);
                  },
                ),
                titlesData: FlTitlesData(
                  show: true,
                  leftTitles: AxisTitles(
                    sideTitles: SideTitles(
                      showTitles: true,
                      reservedSize: 35,
                      getTitlesWidget: (value, meta) => Text(
                        value.toInt().toString(),
                        style: const TextStyle(fontSize: 9, color: Colors.grey),
                      ),
                    ),
                  ),
                  bottomTitles:
                      AxisTitles(sideTitles: SideTitles(showTitles: false)),
                  rightTitles:
                      AxisTitles(sideTitles: SideTitles(showTitles: false)),
                  topTitles:
                      AxisTitles(sideTitles: SideTitles(showTitles: false)),
                ),
                borderData: FlBorderData(show: false),
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildHistogram(List<FlSpot> spots) {
    return Padding(
      padding: const EdgeInsets.all(8),
      child: BarChart(
        BarChartData(
          barGroups: spots
              .map((s) => BarChartGroupData(
                    x: s.x.toInt(),
                    barRods: [
                      BarChartRodData(
                        toY: s.y,
                        color: s.y >= 0
                            ? Colors.green.withValues(alpha: 0.7)
                            : Colors.red.withValues(alpha: 0.7),
                        width: 4,
                        borderRadius: BorderRadius.zero,
                      ),
                    ],
                  ))
              .toList(),
          gridData: FlGridData(show: false),
          titlesData: FlTitlesData(show: false),
          borderData: FlBorderData(show: false),
          maxY: spots.map((s) => s.y.abs()).reduce(math.max) * 1.2,
          minY: -spots.map((s) => s.y.abs()).reduce(math.max) * 1.2,
        ),
        swapAnimationDuration: const Duration(milliseconds: 300),
      ),
    );
  }
}

/// Mum grafiği çizer (fl_chart candlestick kaldırıldığı için CustomPainter).
class CandleChartPainter extends CustomPainter {
  final List<ChartPoint> data;
  final Map<String, IndicatorData> indicators;
  final Set<String> visibleIndicators;
  final double? highlightClose;

  CandleChartPainter({
    required this.data,
    required this.indicators,
    required this.visibleIndicators,
    this.highlightClose,
  });

  @override
  void paint(Canvas canvas, Size size) {
    if (data.isEmpty || size.width <= 0 || size.height <= 0) return;
    var minY = data.map((p) => p.low).reduce(math.min) * 0.995;
    var maxY = data.map((p) => p.high).reduce(math.max) * 1.005;
    if (maxY - minY < 1e-9) maxY = minY + 1;
    double yOf(double v) =>
        size.height - (v - minY) / (maxY - minY) * size.height;

    final gridPaint = Paint()
      ..color = Colors.grey.withValues(alpha: 0.2)
      ..strokeWidth = 0.5;
    for (var i = 0; i <= 4; i++) {
      final y = size.height * i / 4;
      canvas.drawLine(Offset(0, y), Offset(size.width, y), gridPaint);
    }

    final slot = size.width / data.length;
    final bodyW = math.max(1.0, slot * 0.6);
    for (var i = 0; i < data.length; i++) {
      final p = data[i];
      final cx = slot * i + slot / 2;
      final color = p.close >= p.open ? Colors.green : Colors.red;
      final wick = Paint()
        ..color = color
        ..strokeWidth = 1;
      canvas.drawLine(Offset(cx, yOf(p.high)), Offset(cx, yOf(p.low)), wick);
      final top = math.min(yOf(p.open), yOf(p.close));
      final h = math.max(1.0, (yOf(p.open) - yOf(p.close)).abs());
      canvas.drawRect(
        Rect.fromLTWH(cx - bodyW / 2, top, bodyW, h),
        Paint()..color = color,
      );
    }

    for (final name in visibleIndicators) {
      final ind = indicators[name];
      if (ind == null || ind.points.isEmpty) continue;
      final linePaint = Paint()
        ..color = ind.color
        ..strokeWidth = 1.5
        ..style = PaintingStyle.stroke;
      final path = Path();
      for (var j = 0; j < ind.points.length; j++) {
        final s = ind.points[j];
        final x = (s.x / math.max(1, data.length - 1)) * size.width;
        final y = yOf(s.y).clamp(0.0, size.height).toDouble();
        if (j == 0) {
          path.moveTo(x, y);
        } else {
          path.lineTo(x, y);
        }
      }
      canvas.drawPath(path, linePaint);
    }

    if (highlightClose != null) {
      final y = yOf(highlightClose!);
      canvas.drawLine(
        Offset(0, y),
        Offset(size.width, y),
        Paint()
          ..color = Colors.blue.withValues(alpha: 0.5)
          ..strokeWidth = 1,
      );
    }
  }

  @override
  bool shouldRepaint(covariant CandleChartPainter oldDelegate) => true;
}
