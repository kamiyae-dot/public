"""テーマの定義と、各回の問題番号 → テーマの割り当て（人が見直して直す元データ）。
python3 system/tools/themes_src.py で data/themes.json を書き出す（similar は tools/similar.py が追記）。"""
import json, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
T = [  # id, 名前, 分野
 ("em_cap", "コンデンサ・静電気（静電容量・エネルギー・力）", "em"),
 ("em_ind", "相互インダクタンス・磁気回路", "em"),
 ("em_effect", "電気・磁気の諸効果（ファラデー・ゼーベック）", "em"),
 ("em_res", "合成抵抗・ブリッジ回路", "em"),
 ("em_ac", "交流回路の電力・リアクタンス", "em"),
 ("ele_amp", "帰還増幅・発振条件", "ele"),
 ("ele_tr", "トランジスタ回路（バイアス・接地方式）", "ele"),
 ("ele_diode", "ダイオードの種類・波形整形", "ele"),
 ("ele_gate", "ダイオード・トランジスタで作る論理回路", "ele"),
 ("ele_logic", "論理式・論理回路の等価・真理値表", "ele"),
 ("ele_venn", "論理回路とベン図", "ele"),
 ("mea_meter", "分流器・倍率器", "mea"),
 ("mea_hf", "高周波電力の測定（ボロメータ）", "mea"),
 ("mea_bridge", "交流ブリッジによる測定", "mea"),
 ("trn_sync", "同期方式・HDLCのフラグ", "trn"),
 ("trn_code", "伝送路符号（バイポーラ・AMI・CMI・NRZI）・再生中継", "trn"),
 ("trn_pcm", "PCM・標本化・量子化・圧伸・予測符号化", "trn"),
 ("trn_sn", "SN比・デシベル計算", "trn"),
 ("trn_noise", "雑音（熱雑音・雑音指数）", "trn"),
 ("trn_line", "伝送線路の整合・反射・減衰", "trn"),
 ("trn_mod", "変調方式（角度変調・多値変調）", "trn"),
 ("trn_cap", "通信容量・データ信号速度（シャノン）", "trn"),
 ("trn_mux", "多重伝送（エンファシス・TDM）", "trn"),
 ("sw_pkt", "交換方式・交換機の機能", "sw"),
 ("sw_voip", "VoIP・SIP（シグナリング・RTP・URI）", "sw"),
 ("sw_ims", "IMS（IPマルチメディアサブシステム）", "sw"),
 ("sw_ipconv", "PSTNのIP網移行・相互接続・固定電話の提供形態", "sw"),
 ("tr_load", "トラヒック：呼量・呼損率・出線能率", "sw"),
 ("tr_survey", "トラヒック：調査表からの計算", "sw"),
 ("tr_hold", "トラヒック：平均保留時間", "sw"),
 ("sw_ctrl", "輻輳時のトラヒックコントロール", "sw"),
 ("sw_net", "網構成（網状網・メッシュ・相互接続点）", "sw"),
 ("sw_num", "電気通信番号（番号体系・プレフィックス）", "sw"),
 ("sw_np", "番号ポータビリティの接続方式", "sw"),
 ("sw_signal", "電話網の信号方式（応答信号・No.7 ISUP）", "sw"),
 ("ip_tcpip", "TCP/IPの基礎（TCPの機能・IPの役割）", "ip"),
 ("ip_v6", "IPv6ヘッダ（ホップリミット）", "ip"),
 ("ip_icmp", "ICMP・ping", "ip"),
 ("ip_addr", "アドレス解決（ARP・DNS）", "ip"),
 ("ip_sec", "IPsec・ネットワークセキュリティ", "ip"),
 ("ip_qos", "ルータの優先制御（QoS）", "ip"),
 ("ip_route", "ルーティング方式", "ip"),
 ("ip_wan", "広域イーサネット", "ip"),
 ("ip_cloud", "クラウド・ホスティング", "ip"),
 ("ip_lan", "LANのアクセス制御（CSMA/CD）", "ip"),
 ("ip_hw", "コンピュータの記憶装置", "ip"),
 ("rad_wlan", "無線LANのネットワーク構成（インフラ／アドホック）", "rad"),
 ("rad_ss", "スペクトル拡散方式", "rad"),
 ("rad_ofdm", "OFDM方式", "rad"),
 ("rad_cdma", "CDMA方式", "rad"),
 ("rad_sat", "衛星通信（低雑音増幅器）", "rad"),
 ("rad_ant", "アンテナ（開口面・八木・宇田）", "rad"),
 ("rad_mobile", "移動通信サービス（ローミング・APN）", "rad"),
 ("opt_access", "光アクセス網の構成（SS・ADS・HFC・ADSL）", "opt"),
 ("opt_pon", "GE-PON", "opt"),
 ("opt_basic", "光ファイバの構造・屈折（ドーパント・スネル・開口数）", "opt"),
 ("opt_param", "光ファイバの分散・SMファイバのパラメータ", "opt"),
 ("opt_amp", "光増幅・非線形光学効果", "opt"),
 ("opt_ld", "半導体レーザの変調", "opt"),
 ("pwr_harm", "高調波対策・力率改善", "pwr"),
 ("pwr_3ph", "三相交流の結線", "pwr"),
 ("pwr_supply", "電源装置（UPS・スイッチングレギュレータ）と運用", "pwr"),
 ("pwr_protect", "受電設備の保護（漏電遮断器・保護協調）", "pwr"),
 ("cab_metal", "メタリックケーブル", "cab"),
 ("cab_opt", "光ファイバケーブル・ドロップケーブル", "cab"),
]
A = {  # 回: 問1〜問20 のテーマ
 "r03-2": "em_ind em_res ele_amp ele_logic rad_wlan mea_meter trn_sn trn_noise trn_pcm sw_pkt tr_load sw_ctrl opt_access ip_v6 sw_signal ip_tcpip rad_cdma opt_basic pwr_harm cab_metal",
 "r04-1": "em_cap em_res ele_tr ele_logic trn_sync mea_hf trn_line trn_mod trn_code sw_pkt tr_survey sw_net rad_ss sw_num sw_signal ip_hw rad_ofdm opt_param pwr_protect opt_param",
 "r04-2": "em_effect em_res ele_diode ele_venn trn_code mea_meter trn_noise trn_cap trn_pcm sw_voip tr_load opt_access ip_wan ip_tcpip sw_signal ip_sec rad_sat opt_basic pwr_3ph cab_opt",
 "r05-1": "em_cap em_ac ele_gate ele_logic trn_pcm mea_meter trn_noise trn_mux trn_mux sw_voip tr_survey sw_ims ip_addr sw_num sw_ipconv ip_icmp rad_ant opt_basic pwr_supply cab_metal",
 "r05-2": "em_cap em_ac ele_amp ele_logic rad_wlan mea_bridge trn_line trn_sn trn_code ip_qos tr_hold ip_cloud sw_net sw_num ip_lan trn_cap rad_ant opt_basic pwr_supply cab_opt",
 "r06-1": "em_cap em_res ele_tr ele_logic trn_sync mea_meter trn_sn trn_noise trn_mod ip_route tr_load rad_mobile opt_access sw_num sw_signal ip_addr rad_cdma opt_amp pwr_harm cab_metal",
 "r06-2": "em_effect em_res ele_gate ele_logic trn_pcm mea_hf trn_line trn_noise opt_ld sw_pkt tr_load sw_net opt_pon sw_num sw_np ip_tcpip rad_ofdm opt_amp pwr_supply opt_param",
 "r07-1": "em_cap em_ac ele_diode ele_logic trn_pcm mea_meter trn_sn trn_mod trn_code sw_voip tr_survey rad_mobile ip_wan ip_v6 sw_voip ip_icmp rad_sat opt_basic em_ac opt_access",
 "r07-2": "em_ind em_res ele_gate ele_venn trn_sync mea_meter trn_cap trn_line trn_pcm ip_qos tr_hold sw_net sw_ipconv sw_num rad_ss ip_cloud rad_ant opt_pon pwr_3ph opt_amp",
 "r08-1": "em_cap em_res ele_amp ele_logic trn_code mea_bridge trn_line trn_mux trn_code sw_ipconv tr_survey sw_ims opt_access ip_tcpip sw_np ip_sec rad_ant opt_pon pwr_protect cab_opt",
}
# 収録外の古い回から data/extra.json に入れた「出題傾向が高い問題」のテーマ
EXTRA = {
 "r02-2:8-1": "trn_sn", "r02-2:17-1": "rad_sat",
 "r03-1:3-1": "trn_mod", "r03-1:5-1": "trn_mod", "r03-1:9-1": "ip_tcpip", "r03-1:11-1": "tr_load", "r03-1:14-1": "ip_tcpip",
 "r03-1:15-1": "sw_signal", "r03-1:16-1": "ip_sec", "r03-1:17-1": "rad_ant", "r03-1:18-1": "opt_param",
}
ids = {t[0] for t in T}
parts = {}
for ex, s in A.items():
    xs = s.split(); assert len(xs) == 20, ex
    for i, t in enumerate(xs, 1):
        assert t in ids, (ex, i, t); parts[f"{ex}:{i}-1"] = t
unused = ids - set(parts.values()); assert not unused, unused
for k, th in EXTRA.items():
    assert th in ids, (k, th); parts[k] = th
p = ROOT / "data/themes.json"
old = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
out = {"schema": 1, "themes": [{"id": a, "name": b, "topic": c} for a, b, c in T], "parts": parts}
if "similar" in old: out["similar"] = old["similar"]
p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(len(T), "themes,", len(parts), "parts")
