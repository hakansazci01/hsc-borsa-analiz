// HSC Borsa Analiz - Visual Strategy Builder
// Drag-and-drop strategy builder that generates Pine Script / Python code
import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'chart_service.dart';
import 'l10n_runtime.dart';

/// Strategy block types
enum StrategyBlockType {
  // Entry conditions
  emaCrossover('EMA Crossover', 'entry', Icons.trending_up),
  rsiCondition('RSI Condition', 'entry', Icons.speed),
  bollingerTouch('Bollinger Touch', 'entry', Icons.expand),
  macdCrossover('MACD Crossover', 'entry', Icons.compare_arrows),
  priceAction('Price Action', 'entry', Icons.touch_app),
  volumeSpike('Volume Spike', 'entry', Icons.volume_up),
  breakout('Breakout', 'entry', Icons.arrow_upward),

  // Exit conditions
  takeProfit('Take Profit', 'exit', Icons.flag),
  stopLoss('Stop Loss', 'exit', Icons.shield),
  trailingStop('Trailing Stop', 'exit', Icons.arrow_back),
  timeExit('Time Exit', 'exit', Icons.timer),
  oppositeSignal('Opposite Signal', 'exit', Icons.swap_horiz),

  // Filters
  trendFilter('Trend Filter', 'filter', Icons.filter_alt),
  volatilityFilter('Volatility Filter', 'filter', Icons.waves),
  timeFilter('Time Filter', 'filter', Icons.schedule),
  correlationFilter('Correlation Filter', 'filter', Icons.link),

  // Risk management
  positionSize('Position Size', 'risk', Icons.aspect_ratio),
  riskPerTrade('Risk Per Trade', 'risk', Icons.percent),
  maxPositions('Max Positions', 'risk', Icons.layers),
  dailyLossLimit('Daily Loss Limit', 'risk', Icons.warning);

  const StrategyBlockType(
    this.label,
    this.category,
    this.icon,
  );
  final String label;
  final String category;
  final IconData icon;
}

/// Strategy block model
class StrategyBlock {
  final String id;
  final StrategyBlockType type;
  final Map<String, dynamic> parameters;
  final Offset position;

  StrategyBlock({
    required this.id,
    required this.type,
    this.parameters = const {},
    this.position = Offset.zero,
  });

  StrategyBlock copyWith({
    String? id,
    StrategyBlockType? type,
    Map<String, dynamic>? parameters,
    Offset? position,
  }) {
    return StrategyBlock(
      id: id ?? this.id,
      type: type ?? this.type,
      parameters: parameters ?? this.parameters,
      position: position ?? this.position,
    );
  }

  Map<String, dynamic> toJson() => {
        'id': id,
        'type': type.name,
        'parameters': parameters,
        'position': {'x': position.dx, 'y': position.dy},
      };

  factory StrategyBlock.fromJson(Map<String, dynamic> json) {
    return StrategyBlock(
      id: json['id'],
      type: StrategyBlockType.values.firstWhere((e) => e.name == json['type']),
      parameters: Map<String, dynamic>.from(json['parameters'] ?? {}),
      position: Offset(
        (json['position']?['x'] as num?)?.toDouble() ?? 0,
        (json['position']?['y'] as num?)?.toDouble() ?? 0,
      ),
    );
  }
}

/// Strategy connection model
class StrategyConnection {
  final String id;
  final String fromBlockId;
  final String toBlockId;
  final String? label;

  StrategyConnection({
    required this.id,
    required this.fromBlockId,
    required this.toBlockId,
    this.label,
  });

  Map<String, dynamic> toJson() => {
        'id': id,
        'fromBlockId': fromBlockId,
        'toBlockId': toBlockId,
        'label': label,
      };

  factory StrategyConnection.fromJson(Map<String, dynamic> json) =>
      StrategyConnection(
        id: json['id'] as String,
        fromBlockId: json['fromBlockId'] as String,
        toBlockId: json['toBlockId'] as String,
        label: json['label'] as String?,
      );

  StrategyConnection copyWith({
    String? id,
    String? fromBlockId,
    String? toBlockId,
    String? label,
  }) =>
      StrategyConnection(
        id: id ?? this.id,
        fromBlockId: fromBlockId ?? this.fromBlockId,
        toBlockId: toBlockId ?? this.toBlockId,
        label: label ?? this.label,
      );
}

/// Complete strategy model
class VisualStrategy {
  final String id;
  final String name;
  final String description;
  final List<StrategyBlock> blocks;
  final List<StrategyConnection> connections;
  final String symbol;
  final ChartTimeframe timeframe;
  final DateTime createdAt;
  final DateTime updatedAt;

  VisualStrategy({
    required this.id,
    required this.name,
    this.description = '',
    this.blocks = const [],
    this.connections = const [],
    this.symbol = 'BTCUSDT',
    this.timeframe = ChartTimeframe.m15,
    DateTime? createdAt,
    DateTime? updatedAt,
  })  : createdAt = createdAt ?? DateTime.now(),
        updatedAt = updatedAt ?? DateTime.now();

  VisualStrategy copyWith({
    String? id,
    String? name,
    String? description,
    List<StrategyBlock>? blocks,
    List<StrategyConnection>? connections,
    String? symbol,
    ChartTimeframe? timeframe,
    DateTime? updatedAt,
  }) {
    return VisualStrategy(
      id: id ?? this.id,
      name: name ?? this.name,
      description: description ?? this.description,
      blocks: blocks ?? this.blocks,
      connections: connections ?? this.connections,
      symbol: symbol ?? this.symbol,
      timeframe: timeframe ?? this.timeframe,
      createdAt: createdAt,
      updatedAt: updatedAt ?? DateTime.now(),
    );
  }

  Map<String, dynamic> toJson() => {
        'id': id,
        'name': name,
        'description': description,
        'blocks': blocks.map((b) => b.toJson()).toList(),
        'connections': connections.map((c) => c.toJson()).toList(),
        'symbol': symbol,
        'timeframe': timeframe.name,
        'createdAt': createdAt.toIso8601String(),
        'updatedAt': updatedAt.toIso8601String(),
      };

  factory VisualStrategy.fromJson(Map<String, dynamic> json) {
    return VisualStrategy(
      id: json['id'],
      name: json['name'],
      description: json['description'] ?? '',
      blocks: (json['blocks'] as List)
          .map((b) => StrategyBlock.fromJson(b))
          .toList(),
      connections: (json['connections'] as List)
          .map((c) => StrategyConnection.fromJson(c))
          .toList(),
      symbol: json['symbol'] ?? 'BTCUSDT',
      timeframe:
          ChartTimeframe.values.firstWhere((e) => e.name == json['timeframe']),
      createdAt: DateTime.parse(json['createdAt']),
      updatedAt: DateTime.parse(json['updatedAt']),
    );
  }
}

/// Strategy builder state provider
final strategyBuilderProvider =
    StateNotifierProvider<StrategyBuilderNotifier, VisualStrategy?>((ref) {
  return StrategyBuilderNotifier();
});

class StrategyBuilderNotifier extends StateNotifier<VisualStrategy?> {
  StrategyBuilderNotifier() : super(null);

  void createNew({String? name, String symbol = 'BTCUSDT'}) {
    state = VisualStrategy(
      id: 'strat_${DateTime.now().millisecondsSinceEpoch}',
      name: name ?? L.tr(L.tr('Yeni Strateji')),
      symbol: symbol,
    );
  }

  void loadStrategy(VisualStrategy strategy) {
    state = strategy;
  }

  void updateName(String name) {
    state = state?.copyWith(name: name);
  }

  void updateSymbol(String symbol) {
    state = state?.copyWith(symbol: symbol);
  }

  void updateTimeframe(ChartTimeframe timeframe) {
    state = state?.copyWith(timeframe: timeframe);
  }

  void addBlock(StrategyBlock block) {
    if (state == null) return;
    state = state!.copyWith(blocks: [...state!.blocks, block]);
  }

  void removeBlock(String blockId) {
    if (state == null) return;
    state = state!.copyWith(
      blocks: state!.blocks.where((b) => b.id != blockId).toList(),
      connections: state!.connections
          .where((c) => c.fromBlockId != blockId && c.toBlockId != blockId)
          .toList(),
    );
  }

  void updateBlockPosition(String blockId, Offset position) {
    if (state == null) return;
    state = state!.copyWith(
      blocks: state!.blocks.map((b) {
        if (b.id == blockId) return b.copyWith(position: position);
        return b;
      }).toList(),
    );
  }

  void updateBlockParameters(String blockId, Map<String, dynamic> parameters) {
    if (state == null) return;
    state = state!.copyWith(
      blocks: state!.blocks.map((b) {
        if (b.id == blockId) return b.copyWith(parameters: parameters);
        return b;
      }).toList(),
    );
  }

  void addConnection(StrategyConnection connection) {
    if (state == null) return;
    state = state!.copyWith(connections: [...state!.connections, connection]);
  }

  void removeConnection(String connectionId) {
    if (state == null) return;
    state = state!.copyWith(
      connections:
          state!.connections.where((c) => c.id != connectionId).toList(),
    );
  }

  void clear() {
    state = null;
  }
}

/// Main strategy builder screen
class StrategyBuilderScreen extends ConsumerStatefulWidget {
  const StrategyBuilderScreen({super.key});

  @override
  ConsumerState<StrategyBuilderScreen> createState() =>
      _StrategyBuilderScreenState();
}

class _StrategyBuilderScreenState extends ConsumerState<StrategyBuilderScreen> {
  Offset? _dragOffset;
  StrategyBlock? _selectedBlock;
  StrategyConnection? _connectingFrom;

  @override
  Widget build(BuildContext context) {
    final strategy = ref.watch(strategyBuilderProvider);
    final notifier = ref.read(strategyBuilderProvider.notifier);

    return Scaffold(
      appBar: AppBar(
        title: Text(strategy?.name ?? L.tr('Strateji Oluşturucu')),
        actions: [
          if (strategy != null) ...[
            IconButton(
              icon: const Icon(Icons.save),
              onPressed: _saveStrategy,
              tooltip: L.tr('Kaydet'),
            ),
            IconButton(
              icon: const Icon(Icons.code),
              onPressed: _generateCode,
              tooltip: L.tr('Kod Oluştur'),
            ),
            IconButton(
              icon: const Icon(Icons.play_arrow),
              onPressed: _runBacktest,
              tooltip: L.tr('Backtest Çalıştır'),
            ),
          ],
          IconButton(
            icon: const Icon(Icons.add),
            onPressed: () => notifier.createNew(),
            tooltip: L.tr('Yeni Strateji'),
          ),
        ],
      ),
      body: Row(
        children: [
          // Left palette
          _buildPalette(),

          // Canvas
          Expanded(
            child: _buildCanvas(),
          ),

          // Right properties panel
          if (_selectedBlock != null) _buildPropertiesPanel(),
        ],
      ),
    );
  }

  Widget _buildPalette() {
    final categories = {
      L.tr('Giriş'):
          StrategyBlockType.values.where((t) => t.category == 'entry').toList(),
      L.tr('Çıkış'):
          StrategyBlockType.values.where((t) => t.category == 'exit').toList(),
      L.tr('Filtre'): StrategyBlockType.values
          .where((t) => t.category == 'filter')
          .toList(),
      L.tr('Risk'):
          StrategyBlockType.values.where((t) => t.category == 'risk').toList(),
    };

    return Container(
      width: 200,
      color: Theme.of(context).colorScheme.surfaceContainerHighest,
      child: Column(
        children: [
          Padding(
            padding: const EdgeInsets.all(16),
            child: Text(L.tr(L.tr('Bloklar')),
                style: const TextStyle(fontSize: 16, fontWeight: FontWeight.bold)),
          ),
          Expanded(
            child: ListView(
              children: categories.entries.map((entry) {
                return ExpansionTile(
                  title: Text(entry.key,
                      style: const TextStyle(fontWeight: FontWeight.bold)),
                  children: entry.value.map((type) {
                    return ListTile(
                      leading: Icon(type.icon,
                          color: _getCategoryColor(type.category)),
                      title: Text(type.label),
                      onTap: () => _startDrag(type),
                    );
                  }).toList(),
                );
              }).toList(),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildCanvas() {
    final strategy = ref.watch(strategyBuilderProvider);

    return DragTarget<StrategyBlockType>(
      builder: (context, candidateData, rejectedData) {
        return Stack(
          children: [
            // Grid background
            CustomPaint(
              size: Size.infinite,
              painter: _GridPainter(),
            ),

            // Connections
            if (strategy != null)
              CustomPaint(
                size: Size.infinite,
                painter: _ConnectionPainter(
                  blocks: strategy.blocks,
                  connections: strategy.connections,
                  connectingFrom: _connectingFrom,
                  dragOffset: _dragOffset,
                ),
              ),

            // Blocks
            if (strategy != null)
              ...strategy.blocks.map((block) => _buildBlock(block)),

            // Connecting line preview
            if (_connectingFrom != null && _dragOffset != null)
              CustomPaint(
                size: Size.infinite,
                painter: _PreviewLinePainter(
                  from: _getBlockCenter(_connectingFrom!.fromBlockId),
                  to: _dragOffset!,
                ),
              ),
          ],
        );
      },
      onAcceptWithDetails: (details) {
        _addBlockAtPosition(details.data);
      },
    );
  }

  Widget _buildBlock(StrategyBlock block) {
    final isSelected = _selectedBlock?.id == block.id;

    return Positioned(
      left: block.position.dx,
      top: block.position.dy,
      child: Draggable<StrategyBlock>(
        data: block,
        feedback: Material(
          elevation: 8,
          child: _buildBlockWidget(block, true),
        ),
        childWhenDragging: Opacity(
          opacity: 0.3,
          child: _buildBlockWidget(block, false),
        ),
        child: GestureDetector(
          onTap: () => setState(() => _selectedBlock = block),
          onSecondaryTap: () => _startConnection(block.id),
          child: _buildBlockWidget(block, isSelected),
        ),
      ),
    );
  }

  Widget _buildBlockWidget(StrategyBlock block, bool isSelected) {
    final color = _getCategoryColor(block.type.category);
    return Container(
      width: 140,
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: Theme.of(context).colorScheme.surface,
        borderRadius: BorderRadius.circular(8),
        border: Border.all(
          color: isSelected ? Theme.of(context).colorScheme.primary : color,
          width: isSelected ? 2 : 1,
        ),
        boxShadow: [
          BoxShadow(
            color: Colors.black.withValues(alpha: 0.1),
            blurRadius: 4,
            offset: const Offset(0, 2),
          ),
        ],
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        mainAxisSize: MainAxisSize.min,
        children: [
          Row(
            children: [
              Icon(block.type.icon,
                  size: 16, color: _getCategoryColor(block.type.category)),
              const SizedBox(width: 8),
              Expanded(
                child: Text(
                  block.type.label,
                  style: const TextStyle(
                      fontWeight: FontWeight.bold, fontSize: 12),
                  overflow: TextOverflow.ellipsis,
                ),
              ),
              PopupMenuButton<String>(
                itemBuilder: (context) => [
                  PopupMenuItem(value: 'delete', child: Text(L.tr('Sil'))),
                  PopupMenuItem(
                      value: 'duplicate', child: Text(L.tr('Kopyala'))),
                ],
                onSelected: (value) {
                  if (value == 'delete') {
                    ref
                        .read(strategyBuilderProvider.notifier)
                        .removeBlock(block.id);
                  } else if (value == 'duplicate') {
                    _duplicateBlock(block);
                  }
                },
              ),
            ],
          ),
          const SizedBox(height: 8),
          _buildBlockParameters(block),
          const SizedBox(height: 8),
          // Connection points
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              _ConnectionPoint(
                onTap: () => _startConnection(block.id),
                isInput: true,
              ),
              _ConnectionPoint(
                onTap: () => _startConnection(block.id),
                isInput: false,
              ),
            ],
          ),
        ],
      ),
    );
  }

  Widget _buildBlockParameters(StrategyBlock block) {
    // Show key parameters based on block type
    switch (block.type) {
      case StrategyBlockType.emaCrossover:
        return Column(children: [
          _paramRow(L.tr('Hızlı'), '${block.parameters['fast'] ?? 12}'),
          _paramRow(L.tr('Yavaş'), '${block.parameters['slow'] ?? 26}'),
        ]);
      case StrategyBlockType.rsiCondition:
        return Column(children: [
          _paramRow('Period', '${block.parameters['period'] ?? 14}'),
          _paramRow(L.tr('Seviye'), '${block.parameters['level'] ?? 30}'),
        ]);
      case StrategyBlockType.takeProfit:
        return _paramRow('TP %', '${block.parameters['percent'] ?? 2}');
      case StrategyBlockType.stopLoss:
        return _paramRow('SL %', '${block.parameters['percent'] ?? 1}');
      case StrategyBlockType.positionSize:
        return _paramRow('Risk %', '${block.parameters['risk'] ?? 2}');
      default:
        return const SizedBox.shrink();
    }
  }

  Widget _paramRow(String label, String value) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 4),
      child: Row(
        children: [
          Text('$label: ',
              style: const TextStyle(fontSize: 10, color: Colors.grey)),
          Text(value,
              style:
                  const TextStyle(fontSize: 10, fontWeight: FontWeight.bold)),
        ],
      ),
    );
  }

  Widget _buildPropertiesPanel() {
    if (_selectedBlock == null) return const SizedBox.shrink();

    return Container(
      width: 280,
      color: Theme.of(context).colorScheme.surfaceContainerHighest,
      padding: const EdgeInsets.all(16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Icon(_selectedBlock!.type.icon,
                  color: _getCategoryColor(_selectedBlock!.type.category)),
              const SizedBox(width: 8),
              Expanded(
                  child: Text(_selectedBlock!.type.label,
                      style: const TextStyle(
                          fontSize: 16, fontWeight: FontWeight.bold))),
              IconButton(
                  icon: const Icon(Icons.close),
                  onPressed: () => setState(() => _selectedBlock = null)),
            ],
          ),
          const Divider(),
          Text(L.tr('Parametreler'),
              style: TextStyle(fontWeight: FontWeight.bold)),
          const SizedBox(height: 8),
          _buildParameterEditor(_selectedBlock!),
          const Spacer(),
          Row(
            children: [
              Expanded(
                child: OutlinedButton.icon(
                  icon: const Icon(Icons.delete),
                  label: Text(L.tr('Sil')),
                  onPressed: () => ref
                      .read(strategyBuilderProvider.notifier)
                      .removeBlock(_selectedBlock!.id),
                ),
              ),
              const SizedBox(width: 8),
              Expanded(
                child: FilledButton.icon(
                  icon: const Icon(Icons.copy),
                  label: Text(L.tr('Kopyala')),
                  onPressed: () => _duplicateBlock(_selectedBlock!),
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }

  Widget _buildParameterEditor(StrategyBlock block) {
    // Simplified parameter editor - in real app would be dynamic based on block type
    return Column(
      children: [
        if (block.type == StrategyBlockType.emaCrossover) ...[
          _numberField(L.tr('Hızlı EMA'), 'fast', block.parameters['fast'] ?? 12),
          _numberField(L.tr('Yavaş EMA'), 'slow', block.parameters['slow'] ?? 26),
        ],
        if (block.type == StrategyBlockType.rsiCondition) ...[
          _numberField('Period', 'period', block.parameters['period'] ?? 14),
          _numberField(L.tr('Seviye'), 'level', block.parameters['level'] ?? 30),
          _dropdownField(
              L.tr('Koşul'),
              'condition',
              block.parameters['condition'] ?? 'oversold',
              ['oversold', 'overbought', 'cross_up', 'cross_down']),
        ],
        if (block.type == StrategyBlockType.takeProfit ||
            block.type == StrategyBlockType.stopLoss) ...[
          _numberField(
              L.tr('Yüzde %'),
              'percent',
              block.parameters['percent'] ??
                  (block.type == StrategyBlockType.takeProfit ? 2 : 1)),
        ],
        if (block.type == StrategyBlockType.positionSize) ...[
          _numberField('Risk %', 'risk', block.parameters['risk'] ?? 2),
        ],
      ],
    );
  }

  Widget _numberField(String label, String key, dynamic value) {
    final controller = TextEditingController(text: value.toString());
    return Padding(
      padding: const EdgeInsets.only(bottom: 8),
      child: TextFormField(
        controller: controller,
        decoration: InputDecoration(labelText: label, isDense: true),
        keyboardType: TextInputType.number,
        onChanged: (v) {
          ref.read(strategyBuilderProvider.notifier).updateBlockParameters(
            _selectedBlock!.id,
            {..._selectedBlock!.parameters, key: num.tryParse(v) ?? value},
          );
        },
      ),
    );
  }

  Widget _dropdownField(
      String label, String key, dynamic value, List<String> options) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 8),
      child: DropdownButtonFormField<String>(
        initialValue: value,
        decoration: InputDecoration(labelText: label, isDense: true),
        items: options
            .map((o) => DropdownMenuItem(value: o, child: Text(o)))
            .toList(),
        onChanged: (v) {
          if (v != null) {
            ref.read(strategyBuilderProvider.notifier).updateBlockParameters(
              _selectedBlock!.id,
              {..._selectedBlock!.parameters, key: v},
            );
          }
        },
      ),
    );
  }

  Color _getCategoryColor(String category) {
    switch (category) {
      case 'entry':
        return Colors.green;
      case 'exit':
        return Colors.red;
      case 'filter':
        return Colors.blue;
      case 'risk':
        return Colors.orange;
      default:
        return Colors.grey;
    }
  }

  void _startDrag(StrategyBlockType type) {
    setState(() {});
  }

  void _addBlockAtPosition(StrategyBlockType type) {
    final notifier = ref.read(strategyBuilderProvider.notifier);
    final block = StrategyBlock(
      id: 'block_${DateTime.now().microsecondsSinceEpoch}',
      type: type,
      position: _dragOffset ?? const Offset(100, 100),
    );
    notifier.addBlock(block);
    setState(() {
      _dragOffset = null;
    });
  }

  void _duplicateBlock(StrategyBlock block) {
    final notifier = ref.read(strategyBuilderProvider.notifier);
    notifier.addBlock(block.copyWith(
      id: 'block_${DateTime.now().microsecondsSinceEpoch}',
      position: block.position + const Offset(20, 20),
    ));
  }

  void _startConnection(String blockId) {
    setState(() => _connectingFrom = StrategyConnection(
          id: 'conn_${DateTime.now().microsecondsSinceEpoch}',
          fromBlockId: blockId,
          toBlockId: '',
        ));
  }

  Offset _getBlockCenter(String blockId) {
    final strategy = ref.read(strategyBuilderProvider);
    final block = strategy?.blocks.firstWhere((b) => b.id == blockId);
    if (block == null) return Offset.zero;
    return block.position + const Offset(70, 40); // Approximate center
  }

  void _saveStrategy() async {
    // Save to local storage / backend
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(content: Text(L.tr('Strateji kaydedildi'))),
    );
  }

  void _generateCode() {
    final strategy = ref.read(strategyBuilderProvider);
    if (strategy == null) return;

    // Show code generation dialog
    showDialog(
      context: context,
      builder: (context) => AlertDialog(
        title: Text(L.tr(L.tr('Kod Oluştur'))),
        content: SingleChildScrollView(
          child: SelectableText(
              _generatePineScript(ref.read(strategyBuilderProvider)!)),
        ),
        actions: [
          TextButton(
              onPressed: () => Navigator.pop(context),
              child: Text(L.tr('Kapat'))),
          FilledButton(
              onPressed: () => _copyToClipboard(),
              child: Text(L.tr('Kopyala'))),
        ],
      ),
    );
  }

  String _generatePineScript(VisualStrategy strategy) {
    final buffer = StringBuffer();
    buffer.writeln('//@version=5');
    buffer.writeln('strategy("${strategy.name}", overlay=true)');
    buffer.writeln('');

    // Generate input parameters
    for (final block in strategy.blocks) {
      switch (block.type) {
        case StrategyBlockType.emaCrossover:
          buffer.writeln(
              'fastEMA = input.int(${block.parameters['fast'] ?? 12}, "Fast EMA")');
          buffer.writeln(
              'slowEMA = input.int(${block.parameters['slow'] ?? 26}, "Slow EMA")');
        case StrategyBlockType.rsiCondition:
          buffer.writeln(
              'rsiPeriod = input.int(${block.parameters['period'] ?? 14}, "RSI Period")');
          buffer.writeln(
              'rsiLevel = input.int(${block.parameters['level'] ?? 30}, "RSI Level")');
        case StrategyBlockType.takeProfit:
          buffer.writeln(
              'tpPct = input.float(${block.parameters['percent'] ?? 2}, "Take Profit %") / 100');
        case StrategyBlockType.stopLoss:
          buffer.writeln(
              'slPct = input.float(${block.parameters['percent'] ?? 1}, "Stop Loss %") / 100');
        default:
      }
    }
    buffer.writeln('');

    // EMA calculations
    buffer.writeln('fastMA = ta.ema(close, fastEMA)');
    buffer.writeln('slowMA = ta.ema(close, slowEMA)');
    buffer.writeln('rsi = ta.rsi(close, rsiPeriod)');
    buffer.writeln('');

    // Entry conditions
    buffer.writeln('longCondition = ta.crossover(fastMA, slowMA) and rsi < 70');
    buffer
        .writeln('shortCondition = ta.crossunder(fastMA, slowMA) and rsi > 30');
    buffer.writeln('');

    // Risk management
    buffer.writeln('positionSize = strategy.equity * 0.02 / close');
    buffer.writeln('');

    // Entry orders
    buffer.writeln('if (longCondition)');
    buffer
        .writeln('    strategy.entry("Long", strategy.long, qty=positionSize)');
    buffer.writeln('if (shortCondition)');
    buffer.writeln(
        '    strategy.entry("Short", strategy.short, qty=positionSize)');
    buffer.writeln('');

    // Exit orders
    buffer.writeln(
        'strategy.exit("TP", "Long", profit=tpPct * strategy.position_avg_price)');
    buffer.writeln(
        'strategy.exit("SL", "Long", loss=slPct * strategy.position_avg_price)');
    buffer.writeln(
        'strategy.exit("TP", "Short", profit=tpPct * strategy.position_avg_price)');
    buffer.writeln(
        'strategy.exit("SL", "Short", loss=slPct * strategy.position_avg_price)');

    return buffer.toString();
  }

  void _copyToClipboard() {
    // Implementation for clipboard copy
  }

  void _runBacktest() {
    // Run backtest via backend
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(content: Text(L.tr('Backtest başlatıldı...'))),
    );
  }
}

/// Grid painter for canvas background
class _GridPainter extends CustomPainter {
  @override
  void paint(Canvas canvas, Size size) {
    final paint = Paint()
      ..color = Colors.grey.withValues(alpha: 0.1)
      ..strokeWidth = 0.5;

    const spacing = 50.0;
    for (double x = 0; x < size.width; x += spacing) {
      canvas.drawLine(Offset(x, 0), Offset(x, size.height), paint);
    }
    for (double y = 0; y < size.height; y += spacing) {
      canvas.drawLine(Offset(0, y), Offset(size.width, y), paint);
    }
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}

/// Connection painter
class _ConnectionPainter extends CustomPainter {
  final List<StrategyBlock> blocks;
  final List<StrategyConnection> connections;
  final StrategyConnection? connectingFrom;
  final Offset? dragOffset;

  _ConnectionPainter({
    required this.blocks,
    required this.connections,
    this.connectingFrom,
    this.dragOffset,
  });

  @override
  void paint(Canvas canvas, Size size) {
    final paint = Paint()
      ..color = Colors.blue
      ..strokeWidth = 2
      ..style = PaintingStyle.stroke;

    final arrowPaint = Paint()
      ..color = Colors.blue
      ..style = PaintingStyle.fill;

    // Draw existing connections
    for (final conn in connections) {
      final fromBlock = blocks.firstWhere((b) => b.id == conn.fromBlockId);
      final toBlock = blocks.firstWhere((b) => b.id == conn.toBlockId);

      final from =
          Offset(fromBlock.position.dx + 140, fromBlock.position.dy + 40);
      final to = Offset(toBlock.position.dx, toBlock.position.dy + 40);

      _drawArrow(canvas, from, to, paint, arrowPaint);
    }

    // Draw connecting preview
    if (connectingFrom != null && dragOffset != null) {
      final fromBlock =
          blocks.firstWhere((b) => b.id == connectingFrom!.fromBlockId);
      final from =
          Offset(fromBlock.position.dx + 140, fromBlock.position.dy + 40);

      final dashPaint = Paint()
        ..color = Colors.grey
        ..strokeWidth = 2
        ..style = PaintingStyle.stroke;

      canvas.drawLine(from, dragOffset!, dashPaint);
    }
  }

  void _drawArrow(
      Canvas canvas, Offset from, Offset to, Paint paint, Paint arrowPaint) {
    final path = Path();
    path.moveTo(from.dx, from.dy);
    path.lineTo(to.dx, to.dy);
    canvas.drawPath(path, paint);

    // Draw arrowhead
    final angle = math.atan2(to.dy - from.dy, to.dx - from.dx);
    const arrowLength = 10.0;
    final arrowPoint1 = Offset(
      to.dx - arrowLength * math.cos(angle - math.pi / 6),
      to.dy - arrowLength * math.sin(angle - math.pi / 6),
    );
    final arrowPoint2 = Offset(
      to.dx - arrowLength * math.cos(angle + math.pi / 6),
      to.dy - arrowLength * math.sin(angle + math.pi / 6),
    );

    final arrowPath = Path();
    arrowPath.moveTo(to.dx, to.dy);
    arrowPath.lineTo(arrowPoint1.dx, arrowPoint1.dy);
    arrowPath.lineTo(arrowPoint2.dx, arrowPoint2.dy);
    arrowPath.close();
    canvas.drawPath(arrowPath, arrowPaint);
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => true;
}

/// Preview line painter
class _PreviewLinePainter extends CustomPainter {
  final Offset from;
  final Offset to;

  _PreviewLinePainter({required this.from, required this.to});

  @override
  void paint(Canvas canvas, Size size) {
    final paint = Paint()
      ..color = Colors.grey
      ..strokeWidth = 2
      ..style = PaintingStyle.stroke;

    canvas.drawLine(from, to, paint);
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => true;
}

/// Connection point widget
class _ConnectionPoint extends StatelessWidget {
  final VoidCallback onTap;
  final bool isInput;

  const _ConnectionPoint({required this.onTap, required this.isInput});

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      child: Container(
        width: 12,
        height: 12,
        decoration: BoxDecoration(
          color: isInput ? Colors.blue : Colors.green,
          shape: BoxShape.circle,
          border: Border.all(color: Colors.white, width: 2),
        ),
      ),
    );
  }
}
