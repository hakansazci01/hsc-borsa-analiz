// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'offline_cache.dart';

// **************************************************************************
// TypeAdapterGenerator
// **************************************************************************

class CachedMarketDataAdapter extends TypeAdapter<CachedMarketData> {
  @override
  final int typeId = 0;

  @override
  CachedMarketData read(BinaryReader reader) {
    final numOfFields = reader.readByte();
    final fields = <int, dynamic>{
      for (int i = 0; i < numOfFields; i++) reader.readByte(): reader.read(),
    };
    return CachedMarketData(
      symbol: fields[0] as String,
      source: fields[1] as String,
      timestamp: fields[2] as int,
      open: fields[3] as double,
      high: fields[4] as double,
      low: fields[5] as double,
      close: fields[6] as double,
      volume: fields[7] as double,
      bid: fields[8] as double?,
      ask: fields[9] as double?,
    );
  }

  @override
  void write(BinaryWriter writer, CachedMarketData obj) {
    writer
      ..writeByte(10)
      ..writeByte(0)
      ..write(obj.symbol)
      ..writeByte(1)
      ..write(obj.source)
      ..writeByte(2)
      ..write(obj.timestamp)
      ..writeByte(3)
      ..write(obj.open)
      ..writeByte(4)
      ..write(obj.high)
      ..writeByte(5)
      ..write(obj.low)
      ..writeByte(6)
      ..write(obj.close)
      ..writeByte(7)
      ..write(obj.volume)
      ..writeByte(8)
      ..write(obj.bid)
      ..writeByte(9)
      ..write(obj.ask);
  }

  @override
  int get hashCode => typeId.hashCode;

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is CachedMarketDataAdapter &&
          runtimeType == other.runtimeType &&
          typeId == other.typeId;
}

class CachedDecisionAdapter extends TypeAdapter<CachedDecision> {
  @override
  final int typeId = 1;

  @override
  CachedDecision read(BinaryReader reader) {
    final numOfFields = reader.readByte();
    final fields = <int, dynamic>{
      for (int i = 0; i < numOfFields; i++) reader.readByte(): reader.read(),
    };
    return CachedDecision(
      seq: fields[0] as int,
      reasonCode: fields[1] as String,
      fingerprint: fields[2] as String,
      device: fields[3] as String,
      status: fields[4] as String,
      net: fields[5] as double,
      timestamp: fields[6] as int,
    );
  }

  @override
  void write(BinaryWriter writer, CachedDecision obj) {
    writer
      ..writeByte(7)
      ..writeByte(0)
      ..write(obj.seq)
      ..writeByte(1)
      ..write(obj.reasonCode)
      ..writeByte(2)
      ..write(obj.fingerprint)
      ..writeByte(3)
      ..write(obj.device)
      ..writeByte(4)
      ..write(obj.status)
      ..writeByte(5)
      ..write(obj.net)
      ..writeByte(6)
      ..write(obj.timestamp);
  }

  @override
  int get hashCode => typeId.hashCode;

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is CachedDecisionAdapter &&
          runtimeType == other.runtimeType &&
          typeId == other.typeId;
}

class CachedPortfolioPositionAdapter
    extends TypeAdapter<CachedPortfolioPosition> {
  @override
  final int typeId = 2;

  @override
  CachedPortfolioPosition read(BinaryReader reader) {
    final numOfFields = reader.readByte();
    final fields = <int, dynamic>{
      for (int i = 0; i < numOfFields; i++) reader.readByte(): reader.read(),
    };
    return CachedPortfolioPosition(
      symbol: fields[0] as String,
      net: fields[1] as double,
      hodlNet: fields[2] as double?,
      quantity: fields[3] as double,
      avgEntryPrice: fields[4] as double,
      currentPrice: fields[5] as double,
      unrealizedPnl: fields[6] as double,
      realizedPnl: fields[7] as double,
    );
  }

  @override
  void write(BinaryWriter writer, CachedPortfolioPosition obj) {
    writer
      ..writeByte(8)
      ..writeByte(0)
      ..write(obj.symbol)
      ..writeByte(1)
      ..write(obj.net)
      ..writeByte(2)
      ..write(obj.hodlNet)
      ..writeByte(3)
      ..write(obj.quantity)
      ..writeByte(4)
      ..write(obj.avgEntryPrice)
      ..writeByte(5)
      ..write(obj.currentPrice)
      ..writeByte(6)
      ..write(obj.unrealizedPnl)
      ..writeByte(7)
      ..write(obj.realizedPnl);
  }

  @override
  int get hashCode => typeId.hashCode;

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is CachedPortfolioPositionAdapter &&
          runtimeType == other.runtimeType &&
          typeId == other.typeId;
}

class CachedSettingsAdapter extends TypeAdapter<CachedSettings> {
  @override
  final int typeId = 3;

  @override
  CachedSettings read(BinaryReader reader) {
    final numOfFields = reader.readByte();
    final fields = <int, dynamic>{
      for (int i = 0; i < numOfFields; i++) reader.readByte(): reader.read(),
    };
    return CachedSettings(
      key: fields[0] as String,
      value: fields[1] as String,
    );
  }

  @override
  void write(BinaryWriter writer, CachedSettings obj) {
    writer
      ..writeByte(2)
      ..writeByte(0)
      ..write(obj.key)
      ..writeByte(1)
      ..write(obj.value);
  }

  @override
  int get hashCode => typeId.hashCode;

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is CachedSettingsAdapter &&
          runtimeType == other.runtimeType &&
          typeId == other.typeId;
}
