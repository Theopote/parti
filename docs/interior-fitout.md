# WP-11 包络内室内平面深化 v0（增量 80）

`parti/interior_fitout.py` 把既有 `solver.py` / `interior_doors.py` /
`stair.py` 接入 `FormRecipe` 体块包络，作为**默认关**的 opt-in 开关：
总图→形体→立面先行，满意后才深化室内（纲领顺序）。

## 契约

- `fit_out_form_recipe(recipe, programs=None, enabled=False)`：
  默认关返回空回执并明说 opt-in，不跑求解器。
- 开启必须逐节点给 `programs={node_id: Program}`；无 program 直接
  报错——不按面积发明房间程序（那是 AI 建筑师/用户的设计决定）。
  一个 program 不静默复制进每个翼楼，未分配的房间型体块具名降级。
- 包络适配：净尺寸 = 节点尺寸 − 2×外墙厚（默认 0.24 m），层高 =
  节点高/层数；净宽 <3 m、层高不在 2.4–5.0 m、program 层数超过
  包络、旋转体块、桥/基座等非房间包络，一律具名跳过不钳制。
- 目标面积超过净包络容量时具名 `area_shortfall`，不静默缩放目标。
- carve 空洞与包络相交时具名：切片平面不减空洞，房间可能与之重叠。

## 输出（契约数据，非 UE 几何）

房间（recipe 世界坐标）、隔墙中心线段（含穿墙的室内门 id）、室内门、
狗腿楼梯梯段（复用 `plan_stair`）、楼梯核上方楼板开洞、家具**锚点**
（具名占地 footprint，供后续 UE 陈设，不声称是家具模型；房间放不下
锚点时具名省略不缩小）。隔墙实体几何/UE 发射不在 v0。

HTTP：`POST /v1/form/interior-fitout`，`{preset|recipe, enabled,
programs: {node_id: {example}}}`，未知字段拒绝。

## 借鉴与拒绝

采纳：ArchViz blockout 工具「体块审批与室内陈设分开、后者 opt-in」
的分工。拒绝：按面积自动生成 program、合并室内质量总分、把锚点
冒充家具模型。

## 边界

旋转包络未拟合（具名跳过）；隔墙无实体几何；家具只有锚点；未进
UE 真机。下一 WP-12 外部互通（OBJ/glTF/GeoJSON 导入、带材质槽导出）。
