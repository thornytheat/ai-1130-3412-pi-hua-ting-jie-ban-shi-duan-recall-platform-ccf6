# 皮划艇结伴时段召回台 · 业务规格

从时间和出发点两路找人，再比较不限制教练分组与带教约束重排后的编组；有接驳班次时，按码头与时段把异地报名者接到出发点，并在下水单上签出接驳座位。

水上运动俱乐部调度员使用 `result.decision` 处理双人艇结伴预约。最终交付为具备等级和时间交集的双人下水编组。

有效请求的业务拒绝在结果体保留原因与交接动作。格式错误返回 422。输入时间使用样例所列业务日序或相对分钟，窗口结束点采用各阶段声明的比较方式。运行凭证按规范化 UTF-8 JSON 计算摘要，可用 `verify` 核对。

## 决策阶段

### launch_clock

在开放时段内召回与服务窗口有正时长交集的划手，按重叠时间排序。

输入字段 `paddlers`、`start`、`end`。
  
对账字段 `time_pool.0.id`、`time_pool.0.minutes`。

### shore_recall

同码头搜索名单和窗口名单保留为独立证据，二者交集用于进入排班候选。有 `services` 时，异地报名 (`arrives` 实际到岸时刻) 改按可赶上的接驳班次重算，本地划手不占接驳座位。

输入字段 `paddlers`、`time_pool`、`pier`；有班次时加 `services`、`start`、`end`。
  
对账字段 `reachable.0.id`、`time_only`、`pier_only`、`offsite_on_shore`。

### session_overlap

对所有候选划手配对，记录水平条件和共同时间筛选前后的差异。有班次时，每人按可选班次窗口参与配对，输出每条可行的共乘方案 `options`（到岸时刻、共同时长、班次）。

输入字段 `reachable`、`minimum_minutes`。
  
对账字段 `pairs.0.members`、`pairs.0.minutes`、`pairs.0.eligible`、`pairs.0.options`。

### instructor_mix

在排序后先为组合预订接驳座位，座位到手才按人数控制教练负荷并占用艇位；可赶班次越少的组合越先排，早班最后一座留给没有后续班次的组合。订不到位只排队（`no-ferry-seat`），不占艇位，空艇可留给有座的组合。

输入字段 `pairs`、`guide_limit`、`boat_limit`；有班次时加 `services`。
  
对账字段 `boat_groups.0.members`、`overflows.0.reason`、`seats_remaining`。

### kayak_assignment

生成一艇一单的分组、教练负荷和未成组转派，不把原始召回当作安排；有接驳时下水单同时签出班次、座号与到岸后下水时刻 `put_in`。

输入字段 `boat_groups`、`overflows`、`coach_counts`、`pier`。
  
对账字段 `decision`、`handoff.launch_list.0.boat`、`handoff.launch_list.0.duration`、`handoff.launch_list.0.seats`。

## 班次变更

`compare` 与 `/api/compare` 接受原单与修订单。若已占座的班次在修订单中停航（`runs=false` 或已不存在），旧下水单失效，结果 `invalidated_orders` 与交接动作 `action.dock_refusal` 标出拒绝放行的班组；该组合若仍有后续班次，则改签而不失效。
