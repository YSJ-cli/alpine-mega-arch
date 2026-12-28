// 资产总览数据。直接用浏览器打开 index.html 即可，所有路径相对该文件。
// 保留 id。换图修改 src，独立缩略图用 poster。封面默认取第一张，也可为组指定 cover。
// slides 可以暂时留空。工程和说明填在 links，二进制工程自动提供下载。
window.snowlineAssets = [
  {
    "id": "atlas",
    "name": "Atlas 运输机",
    "subtitle": "ATLAS B",
    "tag": "AX 218 / ATLAS B",
    "title": "雪线夜航",
    "description": "机头下方的双探照灯随飞机转动。切换日景查看哑光旧漆、补漆色差与融雪流痕。",
    "keywords": "飞行器 运输机 AX 218",
    "links": [
      { "label": "独立工程", "href": "atlas/Atlas_B_雪线夜航.blend" },
      { "label": "涂装对照", "href": "atlas/Atlas_灯光与涂装.html" }
    ],
    "slides": [
      { "label": "夜航全景", "src": "atlas/C1_雪线夜航.jpg" },
      { "label": "机头探照灯", "src": "atlas/C2_双探照灯.jpg" },
      { "label": "尾部示廓灯", "src": "atlas/C3_尾部示廓灯.jpg" },
      { "label": "侧前方", "src": "atlas/C4_侧前方.jpg" },
      { "label": "旧化涂装", "src": "atlas/B1_旧涂装.jpg" },
      { "label": "机头近景", "src": "atlas/B2_旧机头.jpg" },
      { "label": "涵道细节", "src": "atlas/B3_旧涵道.jpg" }
    ],
    "models": [
      {
        "id": "atlas",
        "name": "ATLAS B",
        "caption": "双涵道重型运输机",
        "yaw": -1.05,
        "pitch": 0.279,
        "width": 12.35,
        "height": 5.3,
        "hover": 0.92,
        "pins": [
          {
            "name": "双探照灯",
            "at": [
              7.98,
              -0.64,
              -1.27
            ],
            "yaw": -1.13,
            "pitch": 0.105,
            "zoom": 3.47,
            "slide": "机头探照灯"
          },
          {
            "name": "涵道风扇",
            "at": [
              -1.06,
              -8.1,
              1.82
            ],
            "yaw": -0.63,
            "pitch": 0.78,
            "zoom": 2.88,
            "slide": "涵道细节"
          },
          {
            "name": "尾部示廓灯",
            "at": [
              -7.64,
              0,
              1.6
            ],
            "yaw": 1.98,
            "pitch": 0.26,
            "zoom": 2.9,
            "slide": "尾部示廓灯"
          }
        ]
      }
    ],
    "brief": "双探照灯与翼尖示廓灯随动。切换夜灯，查看夜航时的机身轮廓。"
  },
  {
    "id": "raptor",
    "name": "F-22 猛禽",
    "subtitle": "RAPTOR",
    "tag": "MX-22 / RAPTOR",
    "title": "猛禽外观",
    "description": "保留原库极地涂装、翼尖灯和五个观察机位。机体与新版驾驶舱各自独立，可分镜使用。",
    "keywords": "飞机 猛禽 F22",
    "links": [
      { "label": "整机外观", "href": "f22/MX_f22_raptor_pbr.blend" }
    ],
    "slides": [
      { "label": "左前方俯视", "src": "f22/MX-22.jpg" }
    ],
    "models": [
      {
        "id": "raptor",
        "name": "F-22",
        "caption": "猛禽 · 极地涂装",
        "yaw": -2.24,
        "pitch": 0.46,
        "width": 13.65,
        "height": 6.5
      }
    ],
    "brief": "保留机身分色与极地涂装。驾驶舱细节可在独立的座舱组查看。"
  },
  {
    "id": "cockpit",
    "name": "驾驶舱",
    "subtitle": "COCKPIT",
    "tag": "D1 + D2 / COCKPIT",
    "title": "驾驶舱与光学检视",
    "description": "D1 保留双手操纵和仪表联动。D2 用桥梁与标杆展示凸镜折射，检视背景只供比较。",
    "keywords": "F-22 F22 座舱 玻璃 飞行员",
    "links": [
      { "label": "D 版座舱", "href": "f22/D_磨砂座舱与凸透镜.blend" }
    ],
    "slides": [
      { "label": "驾驶员眼位", "src": "f22/D_座舱全景.jpg" },
      { "label": "镜片折射对比", "src": "f22/D_凸透镜切换对照.gif", "poster": "f22/D_微凸折射.jpg" },
      { "label": "镜框与顶面", "src": "f22/D_镜框与顶面.jpg" },
      { "label": "手套与握把", "src": "f22/D_手套与握把.jpg" },
      { "label": "覆面与包边", "src": "f22/D_覆面与包边.jpg" }
    ]
  },
  {
    "id": "tracked",
    "name": "履带双车",
    "subtitle": "TRACKED",
    "tag": "V02 / TRACKED",
    "title": "吊车与极地探测车",
    "description": "两辆车共用日景和暗场。选中各自的根对象，可独立控制前照灯、尾灯、示廓灯和车顶工作灯。",
    "keywords": "履带车 SALVAGE-04 EXPLORER-07 吊车 探测车",
    "links": [
      { "label": "双车工程", "href": "tracked/Tracked_Pair_PBR.blend" },
      { "label": "吊车 GLB", "href": "tracked/GLB/SALVAGE-04.glb" },
      { "label": "探测车 GLB", "href": "tracked/GLB/EXPLORER-07.glb" }
    ],
    "slides": [
      { "label": "双车总览", "src": "tracked/预览/Pair.jpg" },
      { "label": "暗场前灯", "src": "tracked/预览/Night_Front.jpg" },
      { "label": "暗场尾灯", "src": "tracked/预览/Night_Rear.jpg" },
      { "label": "履带吊车", "src": "tracked/预览/SALVAGE-04_hero.jpg" },
      { "label": "极地探测车", "src": "tracked/预览/EXPLORER-07_hero.jpg" },
      { "label": "吊车四视图", "src": "tracked/SALVAGE-04_四视图.jpg" },
      { "label": "探测车四视图", "src": "tracked/EXPLORER-07_四视图.jpg" }
    ],
    "models": [
      {
        "id": "salvage",
        "name": "SALVAGE-04",
        "caption": "重型履带吊车",
        "yaw": 0.72,
        "pitch": 0.29,
        "width": 16.8,
        "height": 9.3,
        "hover": 0
      },
      {
        "id": "scout",
        "name": "EXPLORER-07",
        "caption": "极地履带探测车",
        "yaw": 0.74,
        "pitch": 0.29,
        "width": 16.8,
        "height": 9.45,
        "hover": 0
      }
    ],
    "brief": "切换两辆履带车，近看车体涂装、照明组件和履带结构。"
  },
  {
    "id": "convoy",
    "name": "轮式车队",
    "subtitle": "CONVOY",
    "tag": "V03 / CONVOY",
    "title": "四车薄雪涂装",
    "description": "车身、货架和玻璃分别呈现薄雪、遮挡与雨刷扫痕。四车共享积雪量，灯光、雨刷和风动可单独调整。",
    "keywords": "货车 卡车 罐车 SURV-08 SALVAGE-03 ARCTIC-08 TANKER-09",
    "links": [
      { "label": "车队工程", "href": "convoy/Snowline_Surface.blend" },
      { "label": "操作说明", "href": "convoy/使用说明.md" }
    ],
    "slides": [
      { "label": "四车总览", "src": "convoy/预览/车队总览.jpg" },
      { "label": "守望", "src": "convoy/预览/整车/01_Surv.jpg" },
      { "label": "开路", "src": "convoy/预览/整车/02_Salvage.jpg" },
      { "label": "极昼", "src": "convoy/预览/整车/03_Arctic.jpg" },
      { "label": "重载", "src": "convoy/预览/整车/04_Tanker.jpg" },
      { "label": "积雪近景", "src": "convoy/预览/积雪近景.jpg" },
      { "label": "雪量对比", "src": "convoy/预览/雪量对比.jpg" },
      { "label": "暮色灯光", "src": "convoy/预览/暮色灯光.jpg" }
    ]
  },
  {
    "id": "explorer",
    "name": "探险者",
    "subtitle": "EXPLORER",
    "tag": "V06 / S01 EXPLORER",
    "title": "极地探险者",
    "description": "防寒服采用 B02 防撕裂布，围巾采用 B03 羊毛。新增背包装备风动，和围巾、帽毛共用 0–6 倍风速控制。",
    "keywords": "角色 人物 风动 装备",
    "links": [
      { "label": "人物工程 V06", "href": "explorer/S01_Explorer_Storm_V06.blend" },
      { "label": "追加与风动说明", "href": "explorer/使用说明.md" }
    ],
    "slides": [
      { "label": "背影近景", "src": "explorer/01_Back.jpg" },
      { "label": "整身风动｜6 秒", "src": "explorer/S01_Storm_V06_6x.mp4", "poster": "explorer/05_Motion.jpg" },
      { "label": "装备风动｜6 秒", "src": "explorer/S01_Gear_V06_6x.mp4", "poster": "explorer/02_Gear.jpg" },
      { "label": "围巾调整对比", "src": "explorer/00_Scarf_Compare.jpg" },
      { "label": "背包装备", "src": "explorer/02_Gear.jpg" },
      { "label": "后颈与围巾", "src": "explorer/03_Nape.jpg" },
      { "label": "全身正背", "src": "explorer/04_Rear.jpg" },
      { "label": "风动机位", "src": "explorer/05_Motion.jpg" },
      { "label": "侧后全身", "src": "explorer/06_Full.jpg" }
    ]
  },
  {
    "id": "bridge",
    "name": "桥体结构",
    "subtitle": "STRUCTURE",
    "tag": "BR / TW / AV",
    "title": "桥面、墙体与索塔",
    "description": "三个独立工程分别覆盖西跨 26 米样段、十字口四向洞壁及塔脚包边与主索支承。鸟瞰工程包含静态对位参照，全桥路网仍沿用原样。",
    "keywords": "桥塔 护栏 墙体 主索 混凝土",
    "links": [
      { "label": "桥体 21 机位审片", "href": "bridge/雪线巨拱_资产审片.html" },
      { "label": "取用与替换说明", "href": "bridge/资产说明.md" },
      { "label": "桥段", "href": "bridge/01_桥面护栏与吊索.blend" },
      { "label": "四向墙体", "href": "bridge/02_十字口四向墙体.blend" },
      { "label": "包边与支承", "href": "bridge/03_鸟瞰包边与主索支承.blend" }
    ],
    "slides": [
      { "label": "全桥鸟瞰", "src": "bridge/预览/17_全桥鸟瞰.jpg" },
      { "label": "桥段与车同框", "src": "bridge/预览/07_同框.jpg" },
      { "label": "车道积雪", "src": "bridge/预览/02_车道.jpg" },
      { "label": "上夹座", "src": "bridge/预览/03_上夹座.jpg" },
      { "label": "下锚座", "src": "bridge/预览/04_下锚座.jpg" },
      { "label": "北口洞壁", "src": "bridge/预览/09_北口逆拍.jpg" },
      { "label": "塔脚包边", "src": "bridge/预览/18_塔脚包边.jpg" },
      { "label": "索塔支承", "src": "bridge/预览/19_索塔支承.jpg" },
      { "label": "销端锁片", "src": "bridge/预览/21_销端锁片.jpg" }
    ]
  },
  {
    "id": "aircraft",
    "name": "飞行器白模",
    "subtitle": "BLOCKOUT",
    "tag": "STUDIES / AIRCRAFT",
    "title": "原库飞行器",
    "description": "左上为 Kestrel，左下为 Tern，右下为 Pika。右上是早期 Atlas 白模，最新版本见第一组。",
    "keywords": "白膜 飞机",
    "links": [
      { "label": "Kestrel", "href": "studies/Kestrel_clay.blend" },
      { "label": "Tern", "href": "studies/Tern_clay.blend" },
      { "label": "Pika", "href": "studies/Pika_clay.blend" }
    ],
    "slides": [
      { "label": "四机方案", "src": "studies/Flight_studies.jpg" }
    ],
    "models": [
      {
        "id": "kestrel",
        "name": "KESTREL",
        "caption": "双发穿梭机",
        "yaw": 0.91,
        "pitch": 0.36,
        "width": 15,
        "height": 8.3
      },
      {
        "id": "tern",
        "name": "TERN",
        "caption": "长翼测绘机",
        "yaw": -1.18,
        "pitch": 0.36,
        "width": 15,
        "height": 8.3
      },
      {
        "id": "pika",
        "name": "PIKA",
        "caption": "四旋翼检修机",
        "yaw": -0.6,
        "pitch": 0.36,
        "width": 15,
        "height": 8.3
      }
    ],
    "brief": "三款飞行器的白模研究。开启线框，可查看机翼与机体的布线。"
  },
  {
    "id": "titles",
    "name": "片名字卡",
    "subtitle": "TYPOGRAPHY",
    "tag": "V01 + V02 / TITLES",
    "title": "六套字形方向",
    "description": "钢拱、宋体、黑体、极昼、重载、风痕均可离线试排。另有透明 4K 图层、可编辑矢量字标以及带许可说明的字体。",
    "keywords": "UI 字体 标题 排版",
    "links": [
      { "label": "V01 试排", "href": "titles/V01/00_字卡试排.html" },
      { "label": "V02 试排", "href": "titles/V02/00_字卡试排.html" },
      { "label": "剪辑说明", "href": "titles/V02/排版与剪辑说明.md" }
    ],
    "slides": [
      { "label": "极昼 / 重载 / 风痕", "src": "titles/V02/01_上镜预览/00_极昼_重载_风痕.jpg" },
      { "label": "钢拱 / 宋体 / 黑体", "src": "titles/V01/01_上镜预览/00_钢拱_宋体_黑体.jpg" },
      { "label": "极昼 · 雪原", "src": "titles/V02/01_上镜预览/01_极昼_雪线巨拱_雪原.jpg" },
      { "label": "重载 · 车队", "src": "titles/V02/01_上镜预览/02_重载_雪线巨拱_车队.jpg" },
      { "label": "风痕 · 塔下", "src": "titles/V02/01_上镜预览/03_风痕_雪线巨拱_塔下.jpg" }
    ]
  },
  {
    "id": "materials",
    "name": "共用材质",
    "subtitle": "MATERIALS",
    "tag": "A01–06 / B01–04",
    "title": "十张材质底图",
    "description": "A 组包含四种钢材、工业面漆与橡胶。B 组包含路面、防撕裂布、羊毛与片麻岩。点开缩略图可逐张查看原图。",
    "keywords": "金属 贴图 底图 材质 面料",
    "links": [
      { "label": "贴图检查", "href": "materials/贴图检查.html" },
      { "label": "来图检测", "href": "materials/来图检测.csv" }
    ],
    "slides": [
      { "label": "材质总览", "src": "materials/十张总览.jpg" },
      { "label": "A01 镀锌钢", "src": "materials/材质用图/A01_BaseColor.jpg" },
      { "label": "A02 轧制钢", "src": "materials/材质用图/A02_BaseColor.jpg" },
      { "label": "A03 铸钢", "src": "materials/材质用图/A03_BaseColor.jpg" },
      { "label": "A04 缎面钢", "src": "materials/材质用图/A04_BaseColor.jpg" },
      { "label": "A05 面漆", "src": "materials/材质用图/A05_BaseColor.jpg" },
      { "label": "A06 橡胶", "src": "materials/材质用图/A06_BaseColor.jpg" },
      { "label": "B01 路面", "src": "materials/材质用图/B01_BaseColor.jpg" },
      { "label": "B02 防撕裂布", "src": "materials/材质用图/B02_BaseColor.jpg" },
      { "label": "B03 羊毛", "src": "materials/材质用图/B03_BaseColor.jpg" },
      { "label": "B04 片麻岩", "src": "materials/材质用图/B04_BaseColor.jpg" }
    ]
  }
];
