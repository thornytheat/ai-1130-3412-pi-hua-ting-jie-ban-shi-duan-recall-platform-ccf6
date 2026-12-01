# 皮划艇结伴时段召回台 · 业务规格

从时间和出发点两路找人，再比较不限制教练分组与带教约束重排后的编组。

水上运动俱乐部调度员使用 `result.decision` 处理双人艇结伴预约。最终交付为具备等级和时间交集的双人下水编组。

有效请求的业务拒绝在结果体保留原因与交接动作。格式错误返回 422。输入时间使用样例所列业务日序或相对分钟，窗口结束点采用各阶段声明的比较方式。运行凭证按规范化 UTF-8 JSON 计算摘要，可用 `verify` 核对。

## 决策阶段

### launch_clock

在开放时段内召回与服务窗口有正时长交集的划手，按重叠时间排序。

输入字段 `paddlers`、`start`、`end`。
  
对账字段 `time_pool.0.id`、`time_pool.0.minutes`。

### shore_recall

同码头搜索名单和窗口名单保留为独立证据，二者交集用于进入排班候选。

输入字段 `paddlers`、`time_pool`、`pier`。
  
对账字段 `reachable.0.id`、`time_only`、`pier_only`。

### session_overlap

对所有候选划手配对，记录水平条件和共同时间筛选前后的差异。

输入字段 `reachable`、`minimum_minutes`。
  
对账字段 `pairs.0.members`、`pairs.0.minutes`、`pairs.0.eligible`。

### instructor_mix

在排序后按人数控制教练负荷，每位划手最多使用一条船。

输入字段 `pairs`、`guide_limit`、`boat_limit`。
  
对账字段 `boat_groups.0.members`、`overflows.0.reason`。

### kayak_assignment

生成一艇一单的分组、教练负荷和未成组转派，不把原始召回当作安排。

输入字段 `boat_groups`、`overflows`、`coach_counts`、`pier`。
  
对账字段 `decision`、`handoff.launch_list.0.boat`、`handoff.launch_list.0.duration`。
