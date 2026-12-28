"""第十项。只在目标相机下调用 apply(scene)，通过 verify(scene) 核对。
无帧处理器、外部资源、工程写盘或渲染。模块导入不接触场景。
"""
import hashlib
import math

_TAG = "_local_cabin_finish_10"
# 机位和材质采用本地摘要比对。记录包含角色、材质摘要、拓扑数量、
# 两个本地包围端点、安装位置、固定纹理偏移和接触强度。
_CAMERAS = ('e213e8822e416c8547c3', '644f96986d6b22c7239e')
_ROOT = '42ebe1141e30bd39f5f4'
_TARGETS = {
    '196c7855fd87afd74b80': ('key', '0416bc4d6aa7e8909cf3', 8, 6, (-0.0065, -0.0115, -0.0095), (0.0065, 0.0115, 0.0095), (5.1833434, 0.078, 0.8863272), 7.71715, 0.4434),
    '76baadebab7b95cc1499': ('key', '05406ba44519af2d470e', 8, 6, (-0.0065, -0.0115, -0.0095), (0.0065, 0.0115, 0.0095), (5.1833434, 0.052, 0.8863272), 17.66299, 0.6127),
    '7e245e9272102aab5e3f': ('key', '05406ba44519af2d470e', 8, 6, (-0.0065, -0.0115, -0.0095), (0.0065, 0.0115, 0.0095), (5.1833434, 0.026, 0.8863272), 27.68305, 0.6459),
    '40078775c6b65bd7c7b2': ('key', '05406ba44519af2d470e', 8, 6, (-0.0065, -0.0115, -0.0095), (0.0065, 0.0115, 0.0095), (5.1833434, 0.0, 0.8863272), 32.73019, 0.6626),
    '0cadb00bbb2c1b858bcf': ('key', '05406ba44519af2d470e', 8, 6, (-0.0065, -0.0115, -0.0095), (0.0065, 0.0115, 0.0095), (5.1833434, -0.026, 0.8863272), 15.65898, 0.6061),
    '01583049f4c35c263b94': ('key', '05406ba44519af2d470e', 8, 6, (-0.0065, -0.0115, -0.0095), (0.0065, 0.0115, 0.0095), (5.1833434, -0.052, 0.8863272), 14.95386, 0.6038),
    'c5a6b6f5b7141dcb7d36': ('key', '0416bc4d6aa7e8909cf3', 8, 6, (-0.0065, -0.0115, -0.0095), (0.0065, 0.0115, 0.0095), (5.1833434, -0.078, 0.8863272), 10.12939, 0.4495),
    'ea8876aeb9b9f326a88f': ('key', '0416bc4d6aa7e8909cf3', 8, 6, (-0.0065, -0.0115, -0.0095), (0.0065, 0.0115, 0.0095), (5.1785617, 0.078, 0.8638299), 23.48947, 0.4833),
    '48a1e88ba48625390e28': ('key', '05406ba44519af2d470e', 8, 6, (-0.0065, -0.0115, -0.0095), (0.0065, 0.0115, 0.0095), (5.1785617, 0.052, 0.8638299), 14.4343, 0.8676),
    '2981039585701f76ab9b': ('key', '05406ba44519af2d470e', 8, 6, (-0.0065, -0.0115, -0.0095), (0.0065, 0.0115, 0.0095), (5.1785617, 0.026, 0.8638299), 7.93982, 0.8367),
    '1110986053f9550772b6': ('key', '05406ba44519af2d470e', 8, 6, (-0.0065, -0.0115, -0.0095), (0.0065, 0.0115, 0.0095), (5.1785617, 0.0, 0.8638299), 27.83149, 0.9315),
    '2f18d4201ba17eb43b0c': ('key', '05406ba44519af2d470e', 8, 6, (-0.0065, -0.0115, -0.0095), (0.0065, 0.0115, 0.0095), (5.1785617, -0.026, 0.8638299), 31.91374, 0.951),
    'acf05d003fd58f6df92d': ('key', '05406ba44519af2d470e', 8, 6, (-0.0065, -0.0115, -0.0095), (0.0065, 0.0115, 0.0095), (5.1785617, -0.052, 0.8638299), 31.65396, 0.9497),
    '7d40930f2a9762069595': ('key', '0416bc4d6aa7e8909cf3', 8, 6, (-0.0065, -0.0115, -0.0095), (0.0065, 0.0115, 0.0095), (5.1785617, -0.078, 0.8638299), 9.53561, 0.448),
    'a11f62efe85f3ed47917': ('key', '0416bc4d6aa7e8909cf3', 8, 6, (-0.0065, -0.0115, -0.0095), (0.0065, 0.0115, 0.0095), (5.1737795, 0.078, 0.8413324), 4.82247, 0.4361),
    '8b8ceefe94b06a83adc6': ('key', '05406ba44519af2d470e', 8, 6, (-0.0065, -0.0115, -0.0095), (0.0065, 0.0115, 0.0095), (5.1737795, 0.052, 0.8413324), 4.74824, 0.8215),
    '14b26eeefef5c6533638': ('key', '05406ba44519af2d470e', 8, 6, (-0.0065, -0.0115, -0.0095), (0.0065, 0.0115, 0.0095), (5.1737795, 0.026, 0.8413324), 18.73922, 0.8882),
    'a9eb2f79e554b79c0ec8': ('key', '05406ba44519af2d470e', 8, 6, (-0.0065, -0.0115, -0.0095), (0.0065, 0.0115, 0.0095), (5.1737795, 0.0, 0.8413324), 12.05918, 0.8563),
    'f439a9aa1f35eb412ed6': ('key', '05406ba44519af2d470e', 8, 6, (-0.0065, -0.0115, -0.0095), (0.0065, 0.0115, 0.0095), (5.1737795, -0.026, 0.8413324), 27.12638, 0.9282),
    '96667951efd40af2c22b': ('key', '05406ba44519af2d470e', 8, 6, (-0.0065, -0.0115, -0.0095), (0.0065, 0.0115, 0.0095), (5.1737795, -0.052, 0.8413324), 11.7994, 0.8551),
    '7841afbbfcea18c922b9': ('key', '0416bc4d6aa7e8909cf3', 8, 6, (-0.0065, -0.0115, -0.0095), (0.0065, 0.0115, 0.0095), (5.1737795, -0.078, 0.8413324), 32.4333, 0.5059),
    '89d30ff2a0794a9190e3': ('key', '0416bc4d6aa7e8909cf3', 8, 6, (-0.0065, -0.0115, -0.0095), (0.0065, 0.0115, 0.0095), (5.1689978, 0.078, 0.818835), 24.75125, 0.4865),
    '35ccaf597645b2fd6c59': ('key', '05406ba44519af2d470e', 8, 6, (-0.0065, -0.0115, -0.0095), (0.0065, 0.0115, 0.0095), (5.1689978, 0.052, 0.818835), 16.4012, 0.6085),
    '96d39b7525a2c09a8f33': ('key', '05406ba44519af2d470e', 8, 6, (-0.0065, -0.0115, -0.0095), (0.0065, 0.0115, 0.0095), (5.1689978, 0.026, 0.818835), 12.61585, 0.596),
    'f6a8c7577ebfdce45c18': ('key', '05406ba44519af2d470e', 8, 6, (-0.0065, -0.0115, -0.0095), (0.0065, 0.0115, 0.0095), (5.1689978, 0.0, 0.818835), 27.05216, 0.6438),
    '449afae460956816b583': ('key', '05406ba44519af2d470e', 8, 6, (-0.0065, -0.0115, -0.0095), (0.0065, 0.0115, 0.0095), (5.1689978, -0.026, 0.818835), 25.08526, 0.6373),
    'd1c9936561557cdb6fe0': ('key', '05406ba44519af2d470e', 8, 6, (-0.0065, -0.0115, -0.0095), (0.0065, 0.0115, 0.0095), (5.1689978, -0.052, 0.818835), 37.88867, 0.6796),
    '4a41d6448a2ea5401e9d': ('key', '0416bc4d6aa7e8909cf3', 8, 6, (-0.0065, -0.0115, -0.0095), (0.0065, 0.0115, 0.0095), (5.1689978, -0.078, 0.818835), 6.97492, 0.4415),
    'ea50238a47b9128ddf4b': ('rocker', '05406ba44519af2d470e', 8, 6, (-0.003, -0.012, -0.002), (0.003, 0.012, 0.002), (5.1840525, 0.11, 0.8800426), 6.38114, 0.66),
    '717f42e96acd0a8a03f0': ('rocker', '05406ba44519af2d470e', 8, 6, (-0.003, -0.012, -0.002), (0.003, 0.012, 0.002), (5.1823893, 0.11, 0.8722174), 20.52056, 0.7137),
    '9bcee83f9fb8445f2a1d': ('rocker', '05406ba44519af2d470e', 8, 6, (-0.003, -0.012, -0.002), (0.003, 0.012, 0.002), (5.1807261, 0.11, 0.8643922), 29.61284, 0.7482),
    'a95f6e28558c989dfcd6': ('rocker', '05406ba44519af2d470e', 8, 6, (-0.003, -0.012, -0.002), (0.003, 0.012, 0.002), (5.1840525, -0.11, 0.8800426), 16.32698, 0.6978),
    '26db70e9dec1fdf8ab7a': ('rocker', '05406ba44519af2d470e', 8, 6, (-0.003, -0.012, -0.002), (0.003, 0.012, 0.002), (5.1823893, -0.11, 0.8722174), 8.64493, 0.6686),
    '49129c78dde0e2e680e0': ('rocker', '05406ba44519af2d470e', 8, 6, (-0.003, -0.012, -0.002), (0.003, 0.012, 0.002), (5.1807261, -0.11, 0.8643922), 12.17051, 0.682),
    '09c01a11611a50f243be': ('knob', '6addc7a57503c826561c', 40, 22, (5.1675048, 0.09856, 0.9049777), (5.1751962, 0.12144, 0.9279814), (0.0, 0.0, 0.0), 35.21665, 0.8582),
    '4eaa175b4104cf65181e': ('knob', '6addc7a57503c826561c', 40, 22, (5.1500902, 0.0968, 0.8230481), (5.1585131, 0.1232, 0.8494949), (0.0, 0.0, 0.0), 32.95286, 0.8486),
    'ce02319008c398f3c26c': ('knob', '6addc7a57503c826561c', 40, 22, (5.1675048, -0.12144, 0.9049777), (5.1751962, -0.09856, 0.9279814), (0.0, 0.0, 0.0), 23.2668, 0.8076),
    'ae8695a64ed589b0a23b': ('knob', '6addc7a57503c826561c', 40, 22, (5.1500902, -0.1232, 0.8230481), (5.1585131, -0.0968, 0.8494949), (0.0, 0.0, 0.0), 5.93581, 0.7343),
    '31d429af4ef128a00a48': ('liner', '906e4db384688e2242dc', 140, 128, (5.0461111, -0.4177692, 0.6821445), (5.1488533, 0.4177226, 1.017789), (0.0, 0.0, 0.0), 15.91876, 0.5623),
    '6016575b2e49eb5f4c09': ('plate', '6addc7a57503c826561c', 8, 6, (-0.0325, -0.138, -0.084), (0.0325, 0.138, 0.084), (5.2194972, 0.0, 0.8592181), 5.56469, 0.5895),
    'bcacf7554da8cd758a3e': ('plate', '05b248117dcecb37e44c', 8, 6, (-0.003, -0.131, -0.0745), (0.003, 0.131, 0.0745), (5.1881967, 0.0, 0.8658713), 10.38917, 0.606),
    '72725a01ce6e6c61c237': ('plate', '05b248117dcecb37e44c', 8, 6, (-0.085, -0.027, -0.1345), (0.085, 0.027, 0.1345), (5.1680002, 0.358, 0.626), 36.0331, 0.6933),
    '194300a9ca255a090a26': ('rim', '05b248117dcecb37e44c', 8, 6, (-0.006, -0.1025, -0.0115), (0.006, 0.1025, 0.0115), (5.1680079, 0.0, 0.7534196), 20.74323, 0.7512),
    'a62c039279c376601624': ('rim', '05b248117dcecb37e44c', 8, 6, (-0.006, -0.0635, -0.0075), (0.006, 0.0635, 0.0075), (5.1364264, -0.2175576, 0.7615144), 1.44534, 0.6742),
    'a234529fe33924b1530c': ('rim', '05b248117dcecb37e44c', 8, 6, (-0.006, -0.0635, -0.0075), (0.006, 0.0635, 0.0075), (5.1568875, -0.2222814, 0.8603073), 8.8676, 0.7038),
    '94c52adb30dd480e50b1': ('rim', '05b248117dcecb37e44c', 8, 6, (-0.006, -0.081, -0.0105), (0.006, 0.081, 0.0105), (5.1183958, 0.2512457, 0.7113894), 6.15848, 0.693),
    'cbcbbb94fb2e1641fdbc': ('rim', '05b248117dcecb37e44c', 8, 6, (-0.006, -0.0635, -0.0075), (0.006, 0.0635, 0.0075), (5.1364264, 0.2175576, 0.7615144), 6.60381, 0.6948),
    'f138bd099f559ef8cd43': ('rim', '05b248117dcecb37e44c', 8, 6, (-0.006, -0.0635, -0.0075), (0.006, 0.0635, 0.0075), (5.1568875, 0.2222814, 0.8603073), 10.98295, 0.7122),
    'd3083f14b82753b2e5f2': ('rim', '05b248117dcecb37e44c', 8, 6, (-0.006, -0.0115, -0.1255), (0.006, 0.0115, 0.1255), (5.1443057, 0.114, 0.6419108), 31.43129, 0.7938),
    '0da42ae29904c94b1d68': ('rim', '05b248117dcecb37e44c', 8, 6, (-0.006, -0.0115, -0.1255), (0.006, 0.0115, 0.1255), (5.1443057, -0.114, 0.6419108), 26.30993, 0.7734),
    '3f92b57f6dbadeba9042': ('rim', '05b248117dcecb37e44c', 8, 6, (-0.006, -0.0075, -0.058), (0.006, 0.0075, 0.058), (5.1626287, -0.1507392, 0.8109108), 32.87864, 0.7996),
    'fc946cc2db95d956907f': ('rim', '05b248117dcecb37e44c', 8, 6, (-0.006, -0.0075, -0.058), (0.006, 0.0075, 0.058), (5.1306853, -0.2890998, 0.8109108), 33.43531, 0.8018),
    'b6712b41be885095c950': ('rim', '05b248117dcecb37e44c', 8, 6, (-0.006, -0.0105, -0.103), (0.006, 0.0105, 0.103), (5.0790739, 0.3360744, 0.6209108), 19.51856, 0.7463),
    '0668f5afed82c6860c44': ('rim', '05b248117dcecb37e44c', 8, 6, (-0.006, -0.0075, -0.058), (0.006, 0.0075, 0.058), (5.1306853, 0.2890998, 0.8109108), 13.91474, 0.7239),
    '26d453e232f8b2971af4': ('rim', '05b248117dcecb37e44c', 8, 6, (-0.006, -0.0075, -0.058), (0.006, 0.0075, 0.058), (5.1626287, 0.1507392, 0.8109108), 15.0652, 0.7285),
    '5508c0cab183ed484361': ('metal', '25e460c395bedb6f0e47', 8, 6, (-0.0019, -0.00135, -0.043), (0.0019, 0.00135, 0.043), (5.129951, 0.2801041, 0.8114929), 22.04213, 0.784),
    '91beb474e7b71ea0f112': ('metal', '25e460c395bedb6f0e47', 8, 6, (-0.0019, -0.00135, -0.043), (0.0019, 0.00135, 0.043), (5.1580253, 0.1585027, 0.8114929), 11.39117, 0.74),
    'f4099b9fe2cf2af24330': ('metal', '25e460c395bedb6f0e47', 8, 6, (-0.0019, -0.00135, -0.043), (0.0019, 0.00135, 0.043), (5.1580253, -0.1585027, 0.8114929), 14.58275, 0.7532),
    '9342a207e3e4fa6b252e': ('metal', '25e460c395bedb6f0e47', 8, 6, (-0.0019, -0.00135, -0.043), (0.0019, 0.00135, 0.043), (5.129951, -0.2801041, 0.8114929), 33.91775, 0.8331),
    'e0e6e6a17195f2990461': ('metal', '25e460c395bedb6f0e47', 8, 6, (-0.00175, -0.1025, -0.0013), (0.00175, 0.1025, 0.0013), (5.1628656, 0.0, 0.7417333), 20.40923, 0.7773),
    'e5bc4281fc933743c806': ('metal', '25e460c395bedb6f0e47', 8, 6, (-0.00175, -0.0635, -0.0013), (0.00175, 0.0635, 0.0013), (5.1356702, 0.2173831, 0.7703692), 9.94383, 0.734),
    '5c451c3925e79732b4d7': ('metal', '25e460c395bedb6f0e47', 8, 6, (-0.00175, -0.0635, -0.0013), (0.00175, 0.0635, 0.0013), (5.1526875, 0.2213117, 0.8525336), 8.38516, 0.7275),
    '01d2a10ccdd1b4292dc7': ('metal', '25e460c395bedb6f0e47', 8, 6, (-0.00175, -0.0635, -0.0013), (0.00175, 0.0635, 0.0013), (5.1356702, -0.2173831, 0.7703692), 31.20863, 0.8219),
    '1029929a1a5c15e17a2c': ('metal', '25e460c395bedb6f0e47', 8, 6, (-0.00175, -0.0635, -0.0013), (0.00175, 0.0635, 0.0013), (5.1526875, -0.2213117, 0.8525336), 15.99298, 0.759),
    '4be19f54eccbab830a62': ('curve', '25e460c395bedb6f0e47', 610, 602, (5.0453196, -0.4075053, 0.6985493), (5.1285033, 7.56e-05, 1.0199111), (0.0, 0.0, 0.0), 35.14243, 0.8776),
    '7f88a85a7d0c0559c703': ('curve', '25e460c395bedb6f0e47', 610, 602, (5.0453196, -7.56e-05, 0.6985493), (5.1285033, 0.4075053, 1.0199111), (0.0, 0.0, 0.0), 8.60782, 0.7627),
    'c69388943856e7df9d28': ('socket', 'e096d9aec33617e8a73d', 8, 6, (-0.00145, -0.01265, -0.0105), (0.00145, 0.01265, 0.0105), (5.1863756, 0.078, 0.8856827), 3.04112, 0.581),
    'f3f5d66f5130f995f93b': ('socket', 'e096d9aec33617e8a73d', 8, 6, (-0.00145, -0.01265, -0.0105), (0.00145, 0.01265, 0.0105), (5.1863756, 0.052, 0.8856827), 11.76229, 0.6106),
    '9f920e1fca260997730d': ('socket', 'e096d9aec33617e8a73d', 8, 6, (-0.00145, -0.01265, -0.0105), (0.00145, 0.01265, 0.0105), (5.1863756, 0.026, 0.8856827), 4.00602, 0.5842),
    '3953711ebed7b5e02fd9': ('socket', 'e096d9aec33617e8a73d', 8, 6, (-0.00145, -0.01265, -0.0105), (0.00145, 0.01265, 0.0105), (5.1863756, 0.0, 0.8856827), 9.05316, 0.6014),
    '6988946e44d587776b9a': ('socket', 'e096d9aec33617e8a73d', 8, 6, (-0.00145, -0.01265, -0.0105), (0.00145, 0.01265, 0.0105), (5.1863756, -0.026, 0.8856827), 3.04112, 0.581),
    '8f5ec35b4a5a3b9154b0': ('socket', 'e096d9aec33617e8a73d', 8, 6, (-0.00145, -0.01265, -0.0105), (0.00145, 0.01265, 0.0105), (5.1863756, -0.052, 0.8856827), 7.64293, 0.5966),
    '132ae2cde40ac9123b26': ('socket', 'e096d9aec33617e8a73d', 8, 6, (-0.00145, -0.01265, -0.0105), (0.00145, 0.01265, 0.0105), (5.1863756, -0.078, 0.8856827), 35.84754, 0.6927),
    '518c0e36242c9447dfb7': ('socket', 'e096d9aec33617e8a73d', 8, 6, (-0.00145, -0.01265, -0.0105), (0.00145, 0.01265, 0.0105), (5.1815939, 0.078, 0.8631853), 13.98897, 0.6182),
    'a27d84506454cedf55c1': ('socket', 'e096d9aec33617e8a73d', 8, 6, (-0.00145, -0.01265, -0.0105), (0.00145, 0.01265, 0.0105), (5.1815939, 0.052, 0.8631853), 1.25978, 0.5749),
    'e873e07164e7fe63f06c': ('socket', 'e096d9aec33617e8a73d', 8, 6, (-0.00145, -0.01265, -0.0105), (0.00145, 0.01265, 0.0105), (5.1815939, 0.026, 0.8631853), 32.65597, 0.6818),
    'f1383e152030400893f7': ('socket', 'e096d9aec33617e8a73d', 8, 6, (-0.00145, -0.01265, -0.0105), (0.00145, 0.01265, 0.0105), (5.1815939, 0.0, 0.8631853), 6.26981, 0.5919),
    'c835d5704ce30115996d': ('socket', 'e096d9aec33617e8a73d', 8, 6, (-0.00145, -0.01265, -0.0105), (0.00145, 0.01265, 0.0105), (5.1815939, -0.026, 0.8631853), 18.10832, 0.6323),
    '3402333fa636b685bd2c': ('socket', 'e096d9aec33617e8a73d', 8, 6, (-0.00145, -0.01265, -0.0105), (0.00145, 0.01265, 0.0105), (5.1815939, -0.052, 0.8631853), 26.56971, 0.6611),
    '6aa6eb43e5b6255d9370': ('socket', 'e096d9aec33617e8a73d', 8, 6, (-0.00145, -0.01265, -0.0105), (0.00145, 0.01265, 0.0105), (5.1815939, -0.078, 0.8631853), 22.41324, 0.6469),
    '60652cb1479425b40967': ('socket', 'e096d9aec33617e8a73d', 8, 6, (-0.00145, -0.01265, -0.0105), (0.00145, 0.01265, 0.0105), (5.1768117, 0.078, 0.8406879), 14.50853, 0.62),
    'eb121d86660cd6205e34': ('socket', 'e096d9aec33617e8a73d', 8, 6, (-0.00145, -0.01265, -0.0105), (0.00145, 0.01265, 0.0105), (5.1768117, 0.052, 0.8406879), 36.25577, 0.6941),
    '2febe9e4ddbc14f585d0': ('socket', 'e096d9aec33617e8a73d', 8, 6, (-0.00145, -0.01265, -0.0105), (0.00145, 0.01265, 0.0105), (5.1768117, 0.026, 0.8406879), 2.2989, 0.5784),
    '8db99a368ec70cf39aa6': ('socket', 'e096d9aec33617e8a73d', 8, 6, (-0.00145, -0.01265, -0.0105), (0.00145, 0.01265, 0.0105), (5.1768117, 0.0, 0.8406879), 2.41023, 0.5788),
    'bc0e8a3e7efb0e694e4b': ('socket', 'e096d9aec33617e8a73d', 8, 6, (-0.00145, -0.01265, -0.0105), (0.00145, 0.01265, 0.0105), (5.1768117, -0.026, 0.8406879), 22.26479, 0.6464),
    '814763ae8e0c6ea95990': ('socket', 'e096d9aec33617e8a73d', 8, 6, (-0.00145, -0.01265, -0.0105), (0.00145, 0.01265, 0.0105), (5.1768117, -0.052, 0.8406879), 34.77131, 0.689),
    '739ecf72c38a5875135f': ('socket', 'e096d9aec33617e8a73d', 8, 6, (-0.00145, -0.01265, -0.0105), (0.00145, 0.01265, 0.0105), (5.1768117, -0.078, 0.8406879), 4.52558, 0.586),
    '47bb9957f43809a66ae2': ('socket', 'e096d9aec33617e8a73d', 8, 6, (-0.00145, -0.01265, -0.0105), (0.00145, 0.01265, 0.0105), (5.17203, 0.078, 0.8181905), 9.38716, 0.6026),
    'd4a22483af735446242d': ('socket', 'e096d9aec33617e8a73d', 8, 6, (-0.00145, -0.01265, -0.0105), (0.00145, 0.01265, 0.0105), (5.17203, 0.052, 0.8181905), 3.6349, 0.583),
    'ee0a580e93b9b319886e': ('socket', 'e096d9aec33617e8a73d', 8, 6, (-0.00145, -0.01265, -0.0105), (0.00145, 0.01265, 0.0105), (5.17203, 0.026, 0.8181905), 6.82648, 0.5938),
    'cf48fe0c6d60075847e9': ('socket', 'e096d9aec33617e8a73d', 8, 6, (-0.00145, -0.01265, -0.0105), (0.00145, 0.01265, 0.0105), (5.17203, 0.0, 0.8181905), 20.03811, 0.6388),
    '341f58b015baafd67387': ('socket', 'e096d9aec33617e8a73d', 8, 6, (-0.00145, -0.01265, -0.0105), (0.00145, 0.01265, 0.0105), (5.17203, -0.026, 0.8181905), 7.45737, 0.596),
    'cc6c14487ea8742136d6': ('socket', 'e096d9aec33617e8a73d', 8, 6, (-0.00145, -0.01265, -0.0105), (0.00145, 0.01265, 0.0105), (5.17203, -0.052, 0.8181905), 12.98696, 0.6148),
    '7033a7b77de8d451a13f': ('socket', 'e096d9aec33617e8a73d', 8, 6, (-0.00145, -0.01265, -0.0105), (0.00145, 0.01265, 0.0105), (5.17203, -0.078, 0.8181905), 15.10231, 0.622),
}


def _token(value):
    return hashlib.sha256(value.encode("utf8")).hexdigest()[:20]


def _near(a,b,tol=0.000035):
    return len(a)==len(b) and all(abs(float(u)-v)<tol for u,v in zip(a,b))


_RANGES = ((_CAMERAS[1],241,600),(_CAMERAS[0],1633,2082))


def _window(scene):
    camera=getattr(scene,"camera",None)
    if camera is None:
        return None
    frame=getattr(scene,"frame_current",-1)
    for token,start,end in _RANGES:
        if start<=frame<=end and _token(camera.name)==token:
            return (start,end)
    return None


def _active(scene):
    camera=getattr(scene,"camera",None)
    if _window(scene) is None:
        return False
    data=getattr(camera,"data",None)
    return (getattr(camera,"type",None)=="CAMERA" and data is not None
            and getattr(data,"type",None)=="PERSP" and abs(data.lens-17.8)<0.15
            and abs(data.sensor_width-36.0)<0.15
            and abs(scene.unit_settings.scale_length-1.0)<0.00001)


def _objects(scene):
    if not _active(scene):
        return
    for obj in scene.objects:
        if obj.type!="MESH" or obj.hide_render or obj.library or obj.override_library:
            continue
        key=_token(obj.name)
        row=_TARGETS.get(key)
        if row is None:
            continue
        parent=obj.parent
        if (not parent or _token(parent.name)!=_ROOT or len(obj.users_scene)!=1
                or len(obj.material_slots)!=1 or obj.data.library or obj.data.shape_keys
                or obj.animation_data or len(obj.constraints) or not _near(obj.scale,(1.,1.,1.))
                or not _near(obj.location,row[6]) or len(obj.data.vertices)!=row[2]
                or len(obj.data.polygons)!=row[3]):
            continue
        corners=list(zip(*obj.bound_box))
        if len(corners)!=3 or not _near(tuple(map(min,corners)),row[4]) or not _near(tuple(map(max,corners)),row[5]):
            continue
        slot=obj.material_slots[0]
        mat=slot.material
        if mat and not mat.library and (mat.get(_TAG)==key or _token(mat.name)==row[1]):
            yield obj,key,row,slot,mat


def _surface(mat):
    tree=mat.node_tree
    if tree is None or mat.animation_data or tree.animation_data:
        return None
    outputs=[n for n in tree.nodes if n.type=="OUTPUT_MATERIAL" and n.is_active_output]
    if len(outputs)!=1:
        return None
    links=outputs[0].inputs["Surface"].links
    if len(links)!=1 or links[0].from_node.type!="BSDF_PRINCIPLED":
        return None
    shader=links[0].from_node
    for name,want in (("Alpha",1.),("Transmission Weight",0.),("Emission Strength",0.)):
        sock=shader.inputs.get(name)
        if not sock or sock.is_linked or abs(sock.default_value-want)>.0001:
            return None
    if shader.inputs["Emission Color"].is_linked:
        return None
    return shader


def _safe_base(mat):
    shader=_surface(mat)
    if not shader:
        return None
    for name in ("Base Color","Roughness","Metallic","Specular IOR Level"):
        if shader.inputs[name].is_linked:
            return None
    return shader


# 新群组只供本项使用。每个实例的原色、粗糙度、高光和金属度均来自源材质。
class _Graph:
    def __init__(self,tree):
        self.tree=tree
        self.i=0

    def node(self,kind,x=None,y=None):
        n=self.tree.nodes.new(kind)
        n.location=(x if x is not None else (self.i//9)*245-1580,
                    y if y is not None else 880-(self.i%9)*300)
        self.i+=1
        return n

    def put(self,sock,value):
        if isinstance(value,(float,int,tuple,list)):
            sock.default_value=value
        else:
            self.tree.links.new(value,sock)

    def op(self,operation,a,b=None,clamp=False):
        n=self.node("ShaderNodeMath")
        n.operation=operation
        n.use_clamp=clamp
        self.put(n.inputs[0],a)
        if b is not None:self.put(n.inputs[1],b)
        return n.outputs[0]

    def vector(self,operation,a,b):
        n=self.node("ShaderNodeVectorMath")
        n.operation=operation
        self.put(n.inputs[0],a)
        self.put(n.inputs[1],b)
        return n.outputs["Vector"]

    def split(self,v):
        n=self.node("ShaderNodeSeparateXYZ")
        self.put(n.inputs[0],v)
        return tuple(n.outputs[i] for i in range(3))

    def combine(self,x,y,z):
        n=self.node("ShaderNodeCombineXYZ")
        for i,v in enumerate((x,y,z)):self.put(n.inputs[i],v)
        return n.outputs[0]

    def noise(self,p,seed,scale,detail):
        n=self.node("ShaderNodeTexNoise")
        n.noise_dimensions="4D"
        for k,v in (("Vector",p),("Scale",scale),("W",seed),("Detail",detail),("Roughness",.49),("Distortion",.08)):
            self.put(n.inputs[k],v)
        return n.outputs["Fac"]

    def mix(self,a,b,fac):
        n=self.node("ShaderNodeMixRGB")
        n.blend_type="MIX"
        for i,v in enumerate((fac,a,b)):self.put(n.inputs[i],v)
        return n.outputs[0]


_FLOAT="NodeSocketFloat"
_COLOR="NodeSocketColor"
_VEC="NodeSocketVector"
_INS=(("中心",_VEC),("半径",_VEC),("偏移",_FLOAT),("频度",_FLOAT),
      ("原色",_COLOR),("原糙度",_FLOAT),("原金属",_FLOAT),("原高光",_FLOAT))
_OUTS=(("颜色",_COLOR),("粗糙度",_FLOAT),("金属度",_FLOAT),("高光",_FLOAT),("高度",_FLOAT))


def _gate(g,windows):
    # 只在新建群组内部记录常值段。每个过渡留在相邻帧的中点附近。
    # 恢复镜头外的原材质响应，既不写场景时间轴，也不使用帧处理器。
    node=g.node("ShaderNodeValue",-2060,-190)
    node.label="仅限指定舱内时段"
    value=node.outputs[0]
    for a,b in windows:
        for frame,level in ((a-.51,0.),(a-.49,1.),(b+.49,1.),(b+.51,0.)):
            value.default_value=level
            if not value.keyframe_insert(data_path="default_value",frame=frame):
                raise RuntimeError("未能限定镜头范围")
    value.default_value=1.
    return value


def _windows(scene):
    present={_window(scene)}
    # 主工程同时保留两段机位。只有实际标记和相机吻合才连带启用另一段。
    for marker in getattr(scene,"timeline_markers",()):
        if not marker.camera:
            continue
        for token,a,b in _RANGES:
            if marker.frame==a and _token(marker.camera.name)==token:
                present.add((a,b))
    return tuple(sorted(present))


def _build(tree,kind,windows):
    for direction,spec in (("INPUT",_INS),("OUTPUT",_OUTS)):
        for name,ty in spec:
            tree.interface.new_socket(name=name,in_out=direction,socket_type=ty)
    g=_Graph(tree)
    src=g.node("NodeGroupInput",-2200,650).outputs
    dst=g.node("NodeGroupOutput",2180,650)
    add=lambda a,b:g.op("ADD",a,b)
    sub=lambda a,b:g.op("SUBTRACT",a,b)
    mul=lambda a,b:g.op("MULTIPLY",a,b)
    div=lambda a,b:g.op("DIVIDE",a,b)
    absolute=lambda a:g.op("ABSOLUTE",a)
    minimum=lambda a,b:g.op("MINIMUM",a,b)
    maximum=lambda a,b:g.op("MAXIMUM",a,b)
    sat=lambda v:g.op("MULTIPLY",v,1.,True)
    ramp=lambda v,a,b:g.op("MULTIPLY",sub(v,a),1./(b-a),True)
    square=lambda a:mul(a,a)
    seed=src["偏移"]
    use=src["频度"]
    # 局部米转毫米。全部采样都锚定刚体自身，远离世界原点也不随相机滑动。
    co=g.node("ShaderNodeTexCoord",-2070,200).outputs["Object"]
    p=g.vector("MULTIPLY",g.vector("SUBTRACT",co,src["中心"]),(1000.,1000.,1000.))
    x,y,z=g.split(p)
    hx,hy,hz=g.split(src["半径"])
    dy=sub(hy,absolute(y))
    dz=sub(hz,absolute(z))
    inset=minimum(dy,dz)
    depth=add(x,hx)
    touch=kind in ("key","rocker","knob")
    metal=kind in ("metal","curve")
    large=kind in ("liner","plate","curve")
    # 一次手指接触、边缘涂层碎裂、擦过的细纹分别取不同物理尺度。
    grain=g.noise(p,seed,.042 if large else .115,1.6)
    chips=g.noise(p,add(seed,3.8),.51 if metal else .38,1.25)
    islands=ramp(add(mul(grain,.62),mul(chips,.38)),.385,.655)
    face=ramp(depth,.08,1.1 if touch else 2.3)
    edge=ramp(inset,-.05,.95 if touch else 1.75)
    active=0.
    bare=0.
    if touch:
        # 交替的落指中心和偏磨。转钮另有环形抓握带，拨片主要在两端接触。
        u=div(y,hy)
        v=div(z,hz)
        off=mul(g.op("SINE",seed),.19)
        offz=mul(g.op("COSINE",mul(seed,2.73)),.16)
        radius=add(square(sub(u,off)),mul(square(sub(v,offz)),1.26))
        pad=ramp(radius,1.04,.055)
        if kind=="knob":
            rr=add(square(u),square(v))
            edge=ramp(rr,.67,1.)
            pad=maximum(mul(pad,.65),ramp(absolute(sub(rr,.64)),.31,.03))
            face=ramp(depth,.08,3.9)
        elif kind=="rocker":
            pad=maximum(mul(pad,.46),mul(ramp(absolute(u),.30,.89),ramp(absolute(v),1.,.3)))
            edge=ramp(inset,.65,.02)
        else:
            edge=sub(1.,edge)
        finger=mul(mul(pad,sub(1.,face)),add(.59,mul(.65,grain)))
        lip=mul(mul(edge,sub(1.,mul(.66,face))),islands)
        active=mul(use,sat(add(finger,mul(lip,.91))))
        dust=mul(mul(ramp(depth,.54,1.16),ramp(inset,1.4,.06)),mul(islands,.28))
    elif kind=="socket":
        # 键座仅最靠近键帽的一圈落尘。保留按键之间的深色分隔。
        active=mul(use,mul(islands,mul(.19,ramp(inset,1.4,.08))))
        dust=mul(mul(ramp(inset,1.6,.06),ramp(depth,2.7,.0)),mul(islands,.62))
    elif kind in ("curve","liner"):
        # 弧形翻边沿实测曲线起伏。两侧包边按距中面的位置分开。
        ay=absolute(y)
        if kind=="curve":
            # 肩部最容易撞擦的短弧，左右件对称，表面纹理不同。
            line=sub(add(z,mul(ay,.64)),116.5)
            band=mul(ramp(absolute(line),4.1,.35),ramp(ay,84.,61.))
            band=mul(band,ramp(ay,12.,26.))
            ridge=maximum(band,mul(.62,ramp(add(hx,x),4.5,.2)))
            recess=ramp(absolute(add(line,5.3)),2.,.08)
        else:
            # 软衬仅压亮突肩与靠手处，不生成露底金属。
            end=mul(ramp(ay,368.,407.),ramp(z,-121.,-157.))
            shoulder=mul(ramp(z,127.,159.),ramp(ay,240.,124.))
            ridge=maximum(end,mul(shoulder,.67))
            recess=mul(ramp(inset,5.,.7),ramp(depth,3.,22.))
        active=mul(use,mul(ridge,add(.16,mul(.84,islands))))
        dust=mul(recess,mul(.24,sub(1.,islands)))
    else:
        width=.59 if metal else (1.9 if kind=="rim" else 2.8)
        # 取正面到棱边的较小距离。侧面靠近后沿只积灰，不当成受碰的前棱。
        rim=mul(ramp(inset,width,.02),ramp(depth,width*1.35,.03))
        ridge=mul(rim,add(.15,mul(islands,.85)))
        active=mul(use,ridge)
        if kind=="plate":
            active=add(active,mul(.105,mul(grain,mul(ramp(inset,8.,2.),sub(1.,face)))))
        recess=mul(ramp(inset,width*2,.02),ramp(depth,width,2.8*width))
        dust=mul(mul(recess,sub(1.,islands)),.39)

    gate=g.op("GREATER_THAN",_gate(g,windows),.5)
    active=mul(active,gate)
    dust=mul(dust,gate)
    # 长轴擦痕。纹距分布约半毫米至一毫米，少量跨过抛光区。
    vertical=g.op("GREATER_THAN",hz,hy)
    slope=mul(.17,g.op("SINE",mul(seed,1.3)))
    along=add(mul(vertical,z),mul(sub(1.,vertical),y))
    across=add(add(mul(vertical,y),mul(sub(1.,vertical),z)),mul(slope,along))
    streak=g.combine(mul(x,.48),mul(along,.085 if metal else .19),mul(across,1.47))
    line=g.noise(streak,add(seed,1.7),1.,.8)
    cut=mul(active,mul(ramp(line,.564,.735),ramp(chips,.386,.60)))
    if metal or kind in ("rim","plate"):
        # 只让已有金属和涂层棱角露出暗淡底材。接触塑料始终保持电介质。
        flake=mul(ramp(chips,.523,.69),ramp(grain,.398,.635))
        bare=mul(active,add(mul(.70 if metal else .39,flake),mul(.22,cut)))
    polish=mul(active,.206 if touch else .139 if metal else .104)
    delta=add(add(mul(dust,.175),mul(cut,.136)),mul(bare,.052))
    rough=minimum(.86,maximum(.225,add(sub(src["原糙度"],polish),delta)))
    reflect=sat(add(src["原高光"],sub(mul(active,.077 if touch else .049),mul(dust,.09))))
    metallic=sat(add(src["原金属"],mul(bare,.63 if metal else .44))) if metal or kind in ("rim","plate") else src["原金属"]
    # 保留键色层级。褪色仅在磨耗区改变几个百分点。
    faded=g.mix(src["原色"],(.535,.496,.424,1.),mul(active,.095 if touch else .045))
    if metal or kind in ("rim","plate"):
        faded=g.mix(faded,(.178,.188,.193,1.),mul(bare,.64))
    scuffed=g.mix(faded,(.39,.375,.328,1.),mul(cut,.12))
    albedo=g.mix(scuffed,(.21,.186,.14,1.),mul(dust,.161))
    # 不做位移。划痕下凹、灰尘微凸，后续接回原有法线。
    height=add(sub(mul(dust,.22),mul(cut,.78)),sub(mul(mul(active,sub(chips,.5)),.16),mul(bare,.24)))
    for name,out in zip(("颜色","粗糙度","金属度","高光","高度"),(albedo,rough,metallic,reflect,height)):
        g.put(dst.inputs[name],out)
    dst.location=(max(n.location[0] for n in tree.nodes)+290,300)


def _wire(mat,group,key,row):
    shader=_safe_base(mat)
    if shader is None:
        raise ValueError("源材质不满足保护条件")
    role,_,_,_,lo,hi,_,seed,use=row
    tree=mat.node_tree
    graph=_Graph(tree)
    x,y=shader.location
    n=graph.node("ShaderNodeGroup",x-640,y+410)
    n.node_tree=group
    n.label="舱内局部服役痕迹"
    n.width=215
    n[_TAG]=key
    center=tuple((a+b)*.5 for a,b in zip(lo,hi))
    half=tuple((b-a)*500 for a,b in zip(lo,hi))
    for name,val in (("中心",center),("半径",half),("偏移",seed),("频度",use)):
        n.inputs[name].default_value=val
    for dest,inp,out in (("Base Color","原色","颜色"),("Roughness","原糙度","粗糙度"),
                         ("Metallic","原金属","金属度"),("Specular IOR Level","原高光","高光")):
        socket=shader.inputs[dest]
        n.inputs[inp].default_value=socket.default_value
        tree.links.new(n.outputs[out],socket)
    bump=graph.node("ShaderNodeBump",x-320,y-445)
    bump.label="触痕细法线"
    bump.inputs["Distance"].default_value=.000039 if role in ("metal","curve","rim") else .000023
    bump.inputs["Strength"].default_value=.32 if role!="liner" else .19
    normal=shader.inputs["Normal"]
    if normal.is_linked:
        tree.links.new(normal.links[0].from_socket,bump.inputs["Normal"])
    tree.links.new(n.outputs["高度"],bump.inputs["Height"])
    tree.links.new(bump.outputs["Normal"],normal)
    mat[_TAG]=key


def _installed(mat,key):
    if mat.get(_TAG)!=key:
        return False
    shader=_surface(mat)
    if shader is None:
        return False
    sources=[]
    for name in ("Base Color","Roughness","Metallic","Specular IOR Level"):
        links=shader.inputs[name].links
        if len(links)!=1:
            return False
        sources.append(links[0].from_node)
    n=sources[0]
    if n.type!="GROUP" or not n.node_tree or n.get(_TAG)!=key or not all(t==n for t in sources):
        return False
    links=shader.inputs["Normal"].links
    if len(links)!=1 or links[0].from_node.type!="BUMP":
        return False
    bump=links[0].from_node
    return (bump.inputs["Height"].is_linked and bump.inputs["Height"].links[0].from_node==n
            and 0<bump.inputs["Distance"].default_value<=.000041)


def verify(scene):
    """只读。返回匹配与接线数量，不输出内部名称。"""
    active=_active(scene)
    found=isolated=0
    for obj,key,row,slot,mat in _objects(scene):
        found+=1
        if slot.link=="OBJECT" and mat.users==1 and _installed(mat,key):
            isolated+=1
    return {"目标机位":active,"预期":len(_TARGETS),"匹配":found,"已隔离":isolated,
            "正式镜":active and _window(scene)==(241,600),
            "独立长版":active and _window(scene)==(1633,2082),
            "全部通过":active and found==isolated==len(_TARGETS),"画面验收":False}


def _install(scene,api):
    candidates=list(_objects(scene))
    pending=[item for item in candidates if not item[4].get(_TAG) and _safe_base(item[4])]
    if not pending:
        return 0
    windows=_windows(scene)
    # 先在独立副本上完整构建和自检，最后一次性改对象槽。数据槽始终只读。
    groups={}
    copies=[]
    prepared=[]
    changed=[]
    try:
        for obj,key,row,slot,original in pending:
            role=row[0]
            if role not in groups:
                tree=api.data.node_groups.new("舱内服役痕迹","ShaderNodeTree")
                groups[role]=tree
                _build(tree,role,windows)
            mat=original.copy()
            copies.append(mat)
            mat.use_fake_user=False
            if mat.node_tree==original.node_tree:
                raise RuntimeError("节点树未隔离")
            _wire(mat,groups[role],key,row)
            if not _installed(mat,key):
                raise RuntimeError("局部接线不完整")
            prepared.append((slot,slot.link,original,mat))
        for slot,link,old,new in prepared:
            changed.append((slot,link,old))
            slot.link="OBJECT"
            slot.material=new
            if slot.material!=new or slot.link!="OBJECT":
                raise RuntimeError("对象材质隔离失败")
        return len(changed)
    except Exception:
        for slot,link,old in reversed(changed):
            if slot.link=="OBJECT":
                slot.material=old if link=="OBJECT" else None
            slot.link=link
        for mat in reversed(copies):
            if mat.users==0:
                api.data.materials.remove(mat)
        for tree in groups.values():
            if tree.users==0:
                action=getattr(getattr(tree,"animation_data",None),"action",None)
                api.data.node_groups.remove(tree)
                if action and not action.users:
                    api.data.actions.remove(action)
        raise RuntimeError("局部旧化未完成，已回退本次更改") from None


def apply(scene):
    """仅供目标镜头的独立场景副本调用。不改变当前帧和相机。"""
    if not _active(scene):
        return 0
    if not any(not mat.get(_TAG) and _safe_base(mat) for _,_,_,_,mat in _objects(scene)):
        return 0
    import bpy
    return _install(scene,bpy)

