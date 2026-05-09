# ASCII Music Visualizer

マイク入力をリアルタイムでFFT解析し、ターミナルにスペクトラムを描画するツールです。

## 必要環境

- Python 3.8 以上
- マイク

## インストール

```bash
pip install -r requirements.txt
```

## 使い方

```bash
python viz.py
```

## キー操作

| キー | 動作 |
|------|------|
| `q` | 終了 |
| `s` | スタイル切替（spectrum / wave / mirror） |
| `+` または `=` | 感度を上げる |
| `-` | 感度を下げる |
