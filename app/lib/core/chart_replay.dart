// HSC Borsa Analiz - Chart Replay
// Historical chart replay with bar-by-bar playback for practice
import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'chart_service.dart';
import 'chart_widgets.dart';
import 'l10n_runtime.dart';

/// Replay state
enum ReplayState { stopped, playing, paused }

/// Replay speed
enum ReplaySpeed { x1, x2, x5, x10, x50 }

/// Replay controller provider
final replayControllerProvider =
    StateNotifierProvider<ReplayController, ReplayState>((ref) {
  return ReplayController();
});

class ReplayController extends StateNotifier<ReplayState> {
  ReplayController() : super(ReplayState.stopped);

  ReplaySpeed _speed = ReplaySpeed.x1;
  DateTime? _currentTime;
  List<ChartPoint> _replayData = [];
  int _currentIndex = 0;
  Timer? _timer;
  final StreamController<ReplayEvent> _eventController =
      StreamController.broadcast();

  Stream<ReplayEvent> get events => _eventController.stream;
  ReplaySpeed get speed => _speed;
  DateTime? get currentTime => _currentTime;
  int get currentIndex => _currentIndex;
  int get totalBars => _replayData.length;
  double get progress =>
      _replayData.isEmpty ? 0 : _currentIndex / _replayData.length;

  void setData(List<ChartPoint> data) {
    _replayData = data;
    _currentIndex = 0;
    _currentTime = data.isNotEmpty ? data.first.time : null;
    state = ReplayState.stopped;
  }

  void setSpeed(ReplaySpeed speed) {
    _speed = speed;
    _restartTimer();
  }

  void play() {
    if (_replayData.isEmpty) return;
    state = ReplayState.playing;
    _startTimer();
  }

  void pause() {
    state = ReplayState.paused;
    _timer?.cancel();
  }

  void stop() {
    _timer?.cancel();
    _currentIndex = 0;
    _currentTime = _replayData.isNotEmpty ? _replayData.first.time : null;
    state = ReplayState.stopped;
    _eventController.add(ReplayEvent(type: ReplayEventType.positionChanged));
  }

  void seekTo(double progress) {
    if (_replayData.isEmpty) return;
    _currentIndex = (progress * _replayData.length)
        .clamp(0, _replayData.length - 1)
        .toInt();
    _currentTime = _replayData[_currentIndex].time;
    _eventController.add(ReplayEvent(type: ReplayEventType.positionChanged));
  }

  void stepForward() {
    if (_currentIndex < _replayData.length - 1) {
      _currentIndex++;
      _currentTime = _replayData[_currentIndex].time;
      _eventController.add(ReplayEvent(type: ReplayEventType.positionChanged));
    }
  }

  void stepBackward() {
    if (_currentIndex > 0) {
      _currentIndex--;
      _currentTime = _replayData[_currentIndex].time;
      _eventController.add(ReplayEvent(type: ReplayEventType.positionChanged));
    }
  }

  ChartPoint? getCurrentBar() {
    if (_replayData.isEmpty || _currentIndex >= _replayData.length) return null;
    return _replayData[_currentIndex];
  }

  List<ChartPoint> getVisibleBars(int lookback) {
    final start = (_currentIndex - lookback).clamp(0, _replayData.length);
    final end = (_currentIndex + 1).clamp(0, _replayData.length);
    return _replayData.sublist(start, end);
  }

  void _startTimer() {
    _timer?.cancel();
    final interval = _getInterval();
    _timer = Timer.periodic(interval, (_) {
      if (_currentIndex < _replayData.length - 1) {
        _currentIndex++;
        _currentTime = _replayData[_currentIndex].time;
        _eventController.add(ReplayEvent(type: ReplayEventType.barUpdate));
      } else {
        pause();
        _eventController.add(ReplayEvent(type: ReplayEventType.finished));
      }
    });
  }

  void _restartTimer() {
    if (state == ReplayState.playing) {
      _startTimer();
    }
  }

  Duration _getInterval() {
    switch (_speed) {
      case ReplaySpeed.x1:
        return const Duration(milliseconds: 1000);
      case ReplaySpeed.x2:
        return const Duration(milliseconds: 500);
      case ReplaySpeed.x5:
        return const Duration(milliseconds: 200);
      case ReplaySpeed.x10:
        return const Duration(milliseconds: 100);
      case ReplaySpeed.x50:
        return const Duration(milliseconds: 20);
    }
  }

  @override
  void dispose() {
    _timer?.cancel();
    _eventController.close();
    super.dispose();
  }
}

enum ReplayEventType { barUpdate, positionChanged, finished }

class ReplayEvent {
  final ReplayEventType type;
  ReplayEvent({required this.type});
}

/// Replay toolbar widget
class ReplayToolbar extends ConsumerWidget {
  const ReplayToolbar({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final controller = ref.watch(replayControllerProvider.notifier);
    final state = ref.watch(replayControllerProvider);

    return Card(
      margin: const EdgeInsets.all(12),
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            // Progress bar
            Row(
              children: [
                const Icon(Icons.timeline, size: 20),
                const SizedBox(width: 8),
                Expanded(
                  child: Slider(
                    value: controller.progress,
                    onChanged: (v) => controller.seekTo(v),
                    min: 0,
                    max: 1,
                    divisions: 100,
                    label: '${(controller.progress * 100).toInt()}%',
                  ),
                ),
                Text(
                  controller.currentTime != null
                      ? '${controller.currentTime!.hour.toString().padLeft(2, '0')}:${controller.currentTime!.minute.toString().padLeft(2, '0')}'
                      : '--:--',
                  style: const TextStyle(
                      fontSize: 12, fontWeight: FontWeight.bold),
                ),
              ],
            ),

            const SizedBox(height: 8),

            // Controls
            Row(
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                // Speed selector
                PopupMenuButton<ReplaySpeed>(
                  initialValue: controller.speed,
                  onSelected: (s) => controller.setSpeed(s),
                  itemBuilder: (context) => ReplaySpeed.values
                      .map((s) => PopupMenuItem(
                            value: s,
                            child: Text(_getSpeedLabel(s)),
                          ))
                      .toList(),
                  child: Chip(
                    avatar: const Icon(Icons.speed, size: 16),
                    label: Text(_getSpeedLabel(controller.speed)),
                  ),
                ),

                const SizedBox(width: 12),

                // Step backward
                IconButton(
                  icon: const Icon(Icons.skip_previous),
                  onPressed: state == ReplayState.stopped
                      ? controller.stepBackward
                      : null,
                  tooltip: L.tr('Geri (Bar)'),
                ),

                // Play/Pause/Stop
                _playPauseButton(state, controller),

                // Step forward
                IconButton(
                  icon: const Icon(Icons.skip_next),
                  onPressed: state == ReplayState.stopped
                      ? controller.stepForward
                      : null,
                  tooltip: L.tr('İleri (Bar)'),
                ),
              ],
            ),

            // Status
            Text(
              _getStateText(state, controller),
              style: TextStyle(fontSize: 12, color: Colors.grey[600]),
            ),
          ],
        ),
      ),
    );
  }

  String _getSpeedLabel(ReplaySpeed speed) {
    switch (speed) {
      case ReplaySpeed.x1:
        return '1x';
      case ReplaySpeed.x2:
        return '2x';
      case ReplaySpeed.x5:
        return '5x';
      case ReplaySpeed.x10:
        return '10x';
      case ReplaySpeed.x50:
        return '50x';
    }
  }

  Widget _playPauseButton(ReplayState state, ReplayController controller) {
    if (state == ReplayState.playing) {
      return IconButton(
        icon: const Icon(Icons.pause, size: 32),
        onPressed: controller.pause,
        tooltip: L.tr('Duraklat'),
        color: Colors.orange,
      );
    }
    if (state == ReplayState.paused) {
      return Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          IconButton(
            icon: const Icon(Icons.play_arrow, size: 28),
            onPressed: controller.play,
            tooltip: L.tr('Devam Et'),
            color: Colors.green,
          ),
          IconButton(
            icon: const Icon(Icons.stop, size: 28),
            onPressed: controller.stop,
            tooltip: L.tr('Durdur'),
            color: Colors.red,
          ),
        ],
      );
    }
    return IconButton(
      icon: const Icon(Icons.play_arrow, size: 32),
      onPressed: controller.play,
      tooltip: L.tr('Başlat'),
      color: Colors.green,
    );
  }

  String _getStateText(ReplayState state, ReplayController controller) {
    switch (state) {
      case ReplayState.stopped:
        return 'Durduruldu - Bar ${controller.currentIndex + 1}/${controller.totalBars}';
      case ReplayState.playing:
        return 'Oynatılıyor (${_getSpeedLabel(controller.speed)}) - Bar ${controller.currentIndex + 1}/${controller.totalBars}';
      case ReplayState.paused:
        return 'Duraklatıldı - Bar ${controller.currentIndex + 1}/${controller.totalBars}';
    }
  }
}

/// Replay chart widget that shows historical data up to current replay position
class ReplayChartWidget extends ConsumerWidget {
  final String symbol;
  final ChartTimeframe timeframe;
  final int lookbackBars;

  const ReplayChartWidget({
    super.key,
    required this.symbol,
    required this.timeframe,
    this.lookbackBars = 100,
  });

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final controller = ref.watch(replayControllerProvider.notifier);
    final replayData = controller.getVisibleBars(lookbackBars);

    if (replayData.isEmpty) {
      return Center(child: Text(L.tr('Replay verisi yok')));
    }

    final currentBar = controller.getCurrentBar();

    return Padding(
      padding: const EdgeInsets.all(12),
      child: CustomPaint(
        painter: CandleChartPainter(
          data: replayData,
          indicators: const {},
          visibleIndicators: const {},
          highlightClose: currentBar?.close,
        ),
        child: const SizedBox(height: 320),
      ),
    );
  }
}

/// Replay screen
class ReplayScreen extends ConsumerStatefulWidget {
  final String symbol;
  final ChartTimeframe timeframe;

  const ReplayScreen({
    super.key,
    required this.symbol,
    required this.timeframe,
  });

  @override
  ConsumerState<ReplayScreen> createState() => _ReplayScreenState();
}

class _ReplayScreenState extends ConsumerState<ReplayScreen> {
  final ChartService _chartService = ChartService();
  StreamSubscription<ChartUpdate>? _subscription;

  @override
  void initState() {
    super.initState();
    _loadReplayData();
  }

  Future<void> _loadReplayData() async {
    // Load historical data for replay
    final data = _chartService.getData(widget.symbol, limit: 5000);
    ref.read(replayControllerProvider.notifier).setData(data);
  }

  @override
  void dispose() {
    _subscription?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: Text('Chart Replay - ${widget.symbol}'),
        actions: [
          IconButton(
            icon: const Icon(Icons.download),
            onPressed: _exportReplayData,
            tooltip: 'Veriyi Dışa Aktar',
          ),
        ],
      ),
      body: Column(
        children: [
          // Main chart
          Expanded(
            child: ReplayChartWidget(
              symbol: widget.symbol,
              timeframe: widget.timeframe,
              lookbackBars: 200,
            ),
          ),

          // Toolbar
          const ReplayToolbar(),

          // Info panel
          Card(
            margin: const EdgeInsets.all(12),
            child: Padding(
              padding: const EdgeInsets.all(12),
              child: Row(
                children: [
                  Expanded(child: _buildInfoItem('Sembol', widget.symbol)),
                  Expanded(
                      child:
                          _buildInfoItem('Timeframe', widget.timeframe.label)),
                  Expanded(
                      child: _buildInfoItem('Toplam Bar',
                          '${ref.watch(replayControllerProvider.notifier).totalBars}')),
                  Expanded(
                      child: _buildInfoItem('Mevcut Bar',
                          '${ref.watch(replayControllerProvider.notifier).currentIndex + 1}')),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildInfoItem(String label, String value) {
    return Column(
      children: [
        Text(label, style: const TextStyle(fontSize: 12, color: Colors.grey)),
        Text(value,
            style: const TextStyle(fontSize: 16, fontWeight: FontWeight.bold)),
      ],
    );
  }

  void _exportReplayData() {
    // Export replay session data
  }
}
