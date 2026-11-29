"""Interactive, role-aware command line for course acceptance checks."""

from __future__ import annotations

import cmd
import shlex
from datetime import date, datetime
from decimal import Decimal

from booking.application.dto import (
    BookingCommand,
    ChangeCommand,
    OperationLogFilter,
    RoomOffer,
    SearchCriteria,
    SessionContext,
)
from booking.bootstrap import BookingApplication
from booking.domain.change_request import ChangeRequest
from booking.domain.enums import (
    ExceptionResolution,
    OperationAction,
    TargetType,
    UserRole,
)
from booking.domain.order import Order
from booking.domain.values import Money
from booking.infrastructure.demo_seed import DEMO_ACCOUNTS
from booking.infrastructure.runtime import ManualClock


class BookingShell(cmd.Cmd):
    intro = "酒店预订命令行。输入 help 查看命令，输入 quit 退出。"

    def __init__(
        self,
        application: BookingApplication,
        clock: ManualClock | None = None,
        *,
        echo_commands: bool = False,
    ) -> None:
        super().__init__()
        self.application = application
        self.clock = clock
        self.echo_commands = echo_commands
        self.session: SessionContext | None = None
        self._offers: list[RoomOffer] = []
        self._orders: list[Order] = []
        self._changes: list[ChangeRequest] = []

    @property
    def prompt(self) -> str:
        if self.session is None:
            return "guest> "
        return f"{self.session.role.value.lower()}> "

    def onecmd(self, line: str) -> bool:
        try:
            return super().onecmd(line)
        except Exception as error:
            print(f"错误：{error}")
            return False

    def emptyline(self) -> bool:
        return False

    def precmd(self, line: str) -> str:
        if self.echo_commands and line.strip():
            print(f"$ {line}")
        return line

    def do_login(self, line: str) -> None:
        """login <alias|phone> <password>"""

        args = self._args(line, 2, "login <alias|phone> <password>")
        alias, password = args
        account = next(
            (item for item in DEMO_ACCOUNTS if item.alias == alias),
            None,
        )
        phone = account.phone if account else alias
        self.session = self.application.auth.login(phone, password)
        self._offers = []
        self._orders = []
        self._changes = []
        print(
            f"登录成功：{self.session.name}，"
            f"角色={self.session.role.value}，酒店={self.session.hotel_id or '-'}"
        )

    def do_whoami(self, line: str) -> None:
        """whoami — 显示当前账号。"""

        session = self._require_login()
        print(
            f"{session.name} | {session.role.value} | "
            f"{session.phone} | hotel={session.hotel_id or '-'}"
        )

    def do_clock(self, line: str) -> None:
        """clock <ISO datetime> — 设置可重复演示时间。"""

        self._require_login()
        if self.clock is None:
            raise ValueError("当前运行模式不支持修改时间")
        token = self._args(
            line,
            1,
            "clock <ISO datetime>",
        )[0]
        self.clock.set(datetime.fromisoformat(token))
        print(f"演示时间已设置：{self.clock.now().isoformat()}")

    def do_logout(self, line: str) -> None:
        """logout — 退出当前账号。"""

        self.session = None
        self._offers = []
        self._orders = []
        self._changes = []
        print("已退出登录。")

    def do_hotels(self, line: str) -> None:
        """hotels <city> — 查询城市中的酒店。"""

        self._require_login()
        city = self._args(line, 1, "hotels <city>")[0]
        hotels = self.application.catalog.list_hotels(city)
        if not hotels:
            print("没有匹配酒店。")
            return
        for hotel in hotels:
            print(
                f"{hotel.hotel_id}\t{hotel.name}\t{hotel.city}\t"
                f"{hotel.status.value}\t{hotel.address}"
            )

    def do_rooms(self, line: str) -> None:
        """rooms <hotel_id> — 查询酒店房型。"""

        self._require_login()
        hotel_id = self._args(line, 1, "rooms <hotel_id>")[0]
        rooms = self.application.catalog.list_room_types(hotel_id)
        for room in rooms:
            features = "、".join(room.facilities) or "-"
            print(
                f"{room.room_type_id}\t{room.name}\t{room.bed_type}\t"
                f"容量={room.capacity}\t{features}\t{room.status.value}"
            )

    def do_search(self, line: str) -> None:
        """search <city> <in> <out> <guests> [rooms] [facilities]"""

        session = self._require_role(UserRole.CUSTOMER)
        tokens = shlex.split(line)
        if len(tokens) < 4:
            raise ValueError(
                "用法：search <city> <in> <out> <guests> "
                "[rooms] [facility1,facility2]"
            )
        city, check_in, check_out, guests = tokens[:4]
        room_count = int(tokens[4]) if len(tokens) > 4 else 1
        facilities = tuple(tokens[5].split(",")) if len(tokens) > 5 else ()
        criteria = SearchCriteria(
            city=city,
            check_in=date.fromisoformat(check_in),
            check_out=date.fromisoformat(check_out),
            guests=int(guests),
            room_count=room_count,
            facilities=facilities,
        )
        offers = self.application.search.search(criteria)
        self._offers = list(offers)
        if not offers:
            print("没有满足全部夜晚和筛选条件的房型。")
            return
        for index, offer in enumerate(offers, start=1):
            nightly = " + ".join(
                f"{item.business_date.isoformat()}={item.unit_price.amount}"
                for item in offer.nightly_prices
            )
            print(
                f"[{index}] {offer.hotel_name} / {offer.room_type_name} "
                f"总价={offer.total_price.amount} "
                f"可售={offer.available_rooms} 晚价：{nightly}"
            )
        print(
            f"当前账号：{session.name}。使用 book <编号> <request_id> 下单。"
        )

    def do_offers(self, line: str) -> None:
        """offers — 重显上一次查询结果。"""

        if not self._offers:
            print("请先执行 search。")
            return
        for index, offer in enumerate(self._offers, start=1):
            print(
                f"[{index}] {offer.hotel_name} / {offer.room_type_name} "
                f"总价={offer.total_price.amount}"
            )

    def do_book(self, line: str) -> None:
        """book <offer_index> <request_id>"""

        session = self._require_role(UserRole.CUSTOMER)
        tokens = self._args(
            line,
            2,
            "book <offer_index> <request_id>",
        )
        offer = self._offer_at(int(tokens[0]))
        order = self.application.booking.create_order(
            session,
            BookingCommand(
                request_id=tokens[1],
                room_type_id=offer.room_type_id,
                check_in=offer.nightly_prices[0].business_date,
                check_out=date.fromordinal(
                    offer.nightly_prices[-1].business_date.toordinal() + 1
                ),
                guests=offer.capacity * offer.room_count,
                room_count=offer.room_count,
                contact_name=session.name,
                contact_phone=session.phone,
                expected_total=offer.total_price,
            ),
        )
        print(
            f"订单已创建：{order.order_no}，状态={order.status.value}，"
            f"金额={order.total_price.amount}"
        )
        self._refresh_orders()

    def do_orders(self, line: str) -> None:
        """orders [hotel_id] — 列出当前角色可见订单。"""

        session = self._require_login()
        hotel_id = shlex.split(line)[0] if line.strip() else None
        self._orders = list(
            self.application.orders.list_orders(session, hotel_id)
        )
        self._print_orders()

    def do_show(self, line: str) -> None:
        """show <order_index> — 查看订单详情。"""

        order = self._order_at(self._index(line, "show <order_index>"))
        print(
            f"订单号={order.order_no}\n状态={order.status.value}\n"
            f"酒店={order.hotel_id}\n房型={order.room_type_id}\n"
            f"日期={order.check_in}→{order.check_out}\n"
            f"间数={order.room_count}\n金额={order.total_price.amount}\n"
            f"联系人={order.contact_name} {order.contact_phone}\n"
            f"确认期限={order.expires_at or '-'}\n"
            f"实际入住={order.actual_check_in_at or '-'}\n"
            f"实际退房={order.actual_check_out_at or '-'}"
        )

    def do_cancel(self, line: str) -> None:
        """cancel <order_index> [reason]"""

        session = self._require_login()
        tokens = shlex.split(line)
        index = self._parse_index(tokens[0] if tokens else "")
        reason = " ".join(tokens[1:]) or "顾客取消"
        order = self._order_at(index)
        self.application.fulfillment.cancel_order(
            session, order.order_id, reason
        )
        print("订单已取消，全部夜晚库存已释放。")
        self._refresh_orders()

    def do_change(self, line: str) -> None:
        """change <order_index> <offer_index>"""

        session = self._require_role(UserRole.CUSTOMER)
        tokens = shlex.split(line)
        if len(tokens) != 2:
            raise ValueError("用法：change <order_index> <offer_index>")
        order = self._order_at(self._parse_index(tokens[0]))
        offer = self._offer_at(self._parse_index(tokens[1]))
        request = self.application.changes.create_request(
            session,
            ChangeCommand(
                request_id=f"cli-change-{order.order_id}",
                order_id=order.order_id,
                new_room_type_id=offer.room_type_id,
                new_check_in=offer.nightly_prices[0].business_date,
                new_check_out=date.fromordinal(
                    offer.nightly_prices[-1].business_date.toordinal() + 1
                ),
                new_room_count=offer.room_count,
                expected_total=offer.total_price,
            ),
        )
        print(
            f"改期申请已创建：{request.change_request_id}，"
            f"状态={request.status.value}，新报价={request.quoted_price.amount}"
        )

    def do_changes(self, line: str) -> None:
        """changes — 酒店员工查看本店改期申请。"""

        session = self._require_role(UserRole.HOTEL_STAFF)
        self._changes = list(
            self.application.changes.list_hotel_requests(session)
        )
        if not self._changes:
            print("没有改期申请。")
            return
        for index, request in enumerate(self._changes, start=1):
            print(
                f"[{index}] {request.change_request_id}\t"
                f"订单={request.order_id}\t{request.status.value}\t"
                f"{request.new_stay.check_in}→{request.new_stay.check_out}\t"
                f"房型={request.new_room_type_id}\t"
                f"报价={request.quoted_price.amount}"
            )

    def do_approve(self, line: str) -> None:
        """approve <change_index> — 批准改期申请。"""

        session = self._require_role(UserRole.HOTEL_STAFF)
        request = self._change_at(self._index(line, "approve <change_index>"))
        self.application.changes.approve_request(
            session,
            request.change_request_id,
        )
        print("改期已批准，新旧日期库存差额已整体替换。")
        self._changes = []

    def do_reject_change(self, line: str) -> None:
        """reject_change <change_index> <reason>"""

        session = self._require_role(UserRole.HOTEL_STAFF)
        tokens = shlex.split(line)
        if len(tokens) < 2:
            raise ValueError("用法：reject_change <change_index> <reason>")
        request = self._change_at(self._parse_index(tokens[0]))
        self.application.changes.reject_request(
            session,
            request.change_request_id,
            " ".join(tokens[1:]),
        )
        print("改期申请已拒绝，原订单方案保持有效。")
        self._changes = []

    def do_contact(self, line: str) -> None:
        """contact <order_index> <name> <phone>"""

        session = self._require_login()
        tokens = self._args(
            line,
            3,
            "contact <order_index> <name> <phone>",
        )
        order = self._order_at(self._parse_index(tokens[0]))
        self.application.orders.change_contact(
            session,
            order.order_id,
            name=tokens[1],
            phone=tokens[2],
        )
        print("联系人信息已更新。")

    def do_confirm(self, line: str) -> None:
        """confirm <order_index> — 酒店员工确认订单。"""

        self._staff_action(line, "confirm")
        order = self._order_at(self._index(line, "confirm <order_index>"))
        self.application.fulfillment.confirm_order(
            self._require_role(UserRole.HOTEL_STAFF),
            order.order_id,
        )
        print("订单已确认，库存不重复扣减。")
        self._refresh_orders()

    def do_reject(self, line: str) -> None:
        """reject <order_index> <reason>"""

        session = self._require_role(UserRole.HOTEL_STAFF)
        tokens = shlex.split(line)
        if len(tokens) < 2:
            raise ValueError("用法：reject <order_index> <reason>")
        order = self._order_at(self._parse_index(tokens[0]))
        self.application.fulfillment.reject_order(
            session,
            order.order_id,
            " ".join(tokens[1:]),
        )
        print("订单已拒绝，全部夜晚库存已释放。")
        self._refresh_orders()

    def do_checkin(self, line: str) -> None:
        """checkin <order_index> — 办理入住。"""

        self._staff_action(line, "checkin")
        order = self._order_at(self._index(line, "checkin <order_index>"))
        self.application.fulfillment.check_in(
            self._require_role(UserRole.HOTEL_STAFF),
            order.order_id,
        )
        print("入住成功，预订库存已转为在住占用。")
        self._refresh_orders()

    def do_checkout(self, line: str) -> None:
        """checkout <order_index> — 办理退房。"""

        self._staff_action(line, "checkout")
        order = self._order_at(self._index(line, "checkout <order_index>"))
        self.application.fulfillment.check_out(
            self._require_role(UserRole.HOTEL_STAFF),
            order.order_id,
        )
        print("退房成功。提前退房产生的剩余库存不会自动重新销售。")
        self._refresh_orders()

    def do_extend(self, line: str) -> None:
        """extend <order_index> <new_check_out>"""

        session = self._require_role(UserRole.HOTEL_STAFF)
        tokens = self._args(
            line,
            2,
            "extend <order_index> <new_check_out>",
        )
        order = self._order_at(self._parse_index(tokens[0]))
        self.application.fulfillment.extend_stay(
            session,
            order.order_id,
            date.fromisoformat(tokens[1]),
        )
        print("延住成功，新增夜晚使用当前库存和价格快照。")
        self._refresh_orders()

    def do_noshow(self, line: str) -> None:
        """noshow <order_index> <contact_note>"""

        session = self._require_role(UserRole.HOTEL_STAFF)
        tokens = shlex.split(line)
        if len(tokens) < 2:
            raise ValueError("用法：noshow <order_index> <contact_note>")
        order = self._order_at(self._parse_index(tokens[0]))
        self.application.fulfillment.register_no_show(
            session,
            order.order_id,
            " ".join(tokens[1:]),
        )
        print("未到店已人工登记并取消，库存已释放。")
        self._refresh_orders()

    def do_logs(self, line: str) -> None:
        """logs <order_index> — 查询订单操作日志。"""

        session = self._require_login()
        order = self._order_at(self._index(line, "logs <order_index>"))
        for log in self.application.audit.list_order_logs(
            session,
            order.order_id,
        ):
            print(
                f"{log.created_at.isoformat()}\t{log.action.value}\t"
                f"{log.before_status or '-'}->{log.after_status or '-'}\t"
                f"{log.result.value}\t{log.reason}"
            )

    def do_audit(self, line: str) -> None:
        """audit [start=ISO] [end=ISO] [actor=id] [action=NAME] ..."""

        session = self._require_login()
        options: dict[str, str] = {}
        for token in shlex.split(line):
            key, separator, value = token.partition("=")
            if not separator:
                raise ValueError("筛选条件必须使用 key=value")
            options[key] = value
        filters = OperationLogFilter(
            start=(
                datetime.fromisoformat(options["start"])
                if "start" in options
                else None
            ),
            end=(
                datetime.fromisoformat(options["end"])
                if "end" in options
                else None
            ),
            actor_user_id=options.get("actor"),
            hotel_id=options.get("hotel"),
            action=(
                OperationAction(options["action"])
                if "action" in options
                else None
            ),
            target_type=(
                TargetType(options["target_type"])
                if "target_type" in options
                else None
            ),
            target_id=options.get("target_id"),
        )
        logs = self.application.audit.search_logs(session, filters)
        for log in logs:
            print(
                f"{log.created_at.isoformat()}\t{log.actor_user_id}\t"
                f"{log.hotel_id or '-'}\t{log.action.value}\t"
                f"{log.target_type.value}:{log.target_id}\t"
                f"{log.before_status or '-'}->{log.after_status or '-'}\t"
                f"{log.result.value}\t{log.reason}"
            )

    def do_stats(self, line: str) -> None:
        """stats [hotel_id] — 当前、历史预订统计。"""

        session = self._require_login()
        hotel_id = session.hotel_id
        if session.role is UserRole.PLATFORM_ADMIN:
            tokens = shlex.split(line)
            if not tokens:
                raise ValueError("管理员用法：stats <hotel_id>")
            hotel_id = tokens[0]
        if hotel_id is None:
            raise ValueError("缺少酒店编号")
        report = self.application.statistics.hotel_report(session, hotel_id)
        summary = report.summary
        print(
            f"当前订单={summary.current_orders} "
            f"当前间夜={summary.current_room_nights} "
            f"预计金额={summary.current_estimated_amount}"
        )
        print(
            f"完成订单={summary.completed_orders} "
            f"历史间夜={summary.completed_room_nights} "
            f"历史金额={summary.completed_amount} "
            f"今日取消={report.cancelled_orders_today}"
        )
        for label, rows in (
            ("当前", report.current_lines),
            ("历史", report.completed_lines),
        ):
            for row in rows:
                print(
                    f"{label}\t{row.business_date}\t{row.room_type_id}\t"
                    f"间夜={row.room_nights}\t金额={row.estimated_amount}"
                )

    def do_inventory(self, line: str) -> None:
        """inventory <room_type_id> <start> <end>"""

        session = self._require_login()
        tokens = self._args(
            line,
            3,
            "inventory <room_type_id> <start> <end>",
        )
        rows = self.application.catalog.inventory_range(
            session,
            tokens[0],
            date.fromisoformat(tokens[1]),
            date.fromisoformat(tokens[2]),
        )
        for row in rows:
            print(
                f"{row.business_date}\t容量={row.capacity}\t"
                f"停售={row.blocked}\t预订={row.reserved}\t"
                f"在住={row.occupied}\t可售={row.available}"
            )

    def do_price(self, line: str) -> None:
        """price <room_type_id> <date> <amount>"""

        session = self._require_login()
        tokens = self._args(
            line,
            3,
            "price <room_type_id> <date> <amount>",
        )
        result = self.application.catalog.set_daily_price(
            session,
            room_type_id=tokens[0],
            business_date=date.fromisoformat(tokens[1]),
            price=Money(Decimal(tokens[2])),
        )
        print(f"价格已更新：{result.business_date} {result.price.amount}")

    def do_stock(self, line: str) -> None:
        """stock <room_type_id> <date> <capacity> [blocked]"""

        session = self._require_login()
        tokens = shlex.split(line)
        if len(tokens) < 3:
            raise ValueError(
                "用法：stock <room_type_id> <date> <capacity> [blocked]"
            )
        result = self.application.catalog.set_daily_inventory(
            session,
            room_type_id=tokens[0],
            business_date=date.fromisoformat(tokens[1]),
            capacity=int(tokens[2]),
            blocked=int(tokens[3]) if len(tokens) > 3 else 0,
        )
        print(
            f"库存已更新：{result.business_date} "
            f"容量={result.capacity} 停售={result.blocked} "
            f"可售={result.available}"
        )

    def do_create_hotel(self, line: str) -> None:
        """create_hotel <name> <city> <address> <phone>"""

        session = self._require_role(UserRole.PLATFORM_ADMIN)
        tokens = self._args(
            line,
            4,
            "create_hotel <name> <city> <address> <phone>",
        )
        hotel = self.application.catalog.create_hotel(
            session,
            name=tokens[0],
            city=tokens[1],
            address=tokens[2],
            phone=tokens[3],
        )
        print(f"酒店已创建：{hotel.hotel_id}")

    def do_add_room(self, line: str) -> None:
        """add_room <hotel_id> <name> <bed_type> <capacity> [facilities]"""

        session = self._require_login()
        tokens = shlex.split(line)
        if len(tokens) < 4:
            raise ValueError(
                "用法：add_room <hotel_id> <name> <bed_type> "
                "<capacity> [facility1,facility2]"
            )
        room = self.application.catalog.add_room_type(
            session,
            hotel_id=tokens[0],
            name=tokens[1],
            bed_type=tokens[2],
            capacity=int(tokens[3]),
            facilities=(
                tuple(tokens[4].split(",")) if len(tokens) > 4 else ()
            ),
        )
        print(f"房型已创建：{room.room_type_id}")

    def do_create_staff(self, line: str) -> None:
        """create_staff <hotel_id> <name> <phone> <password>"""

        session = self._require_role(UserRole.PLATFORM_ADMIN)
        tokens = self._args(
            line,
            4,
            "create_staff <hotel_id> <name> <phone> <password>",
        )
        staff = self.application.auth.provision_staff(
            session,
            hotel_id=tokens[0],
            name=tokens[1],
            phone=tokens[2],
            initial_password=tokens[3],
        )
        print(f"员工账号已创建：{staff.user_id}")

    def do_suspend(self, line: str) -> None:
        """suspend <hotel_id> <reason>"""

        session = self._require_login()
        tokens = shlex.split(line)
        if len(tokens) < 2:
            raise ValueError("用法：suspend <hotel_id> <reason>")
        impact = self.application.catalog.suspend_hotel(
            session,
            tokens[0],
            " ".join(tokens[1:]),
        )
        print(
            f"酒店已停业；受影响待处理订单={len(impact.affected_orders)}；"
            "旧订单未被自动取消。"
        )

    def do_closure(self, line: str) -> None:
        """closure <hotel_id> <start> <end> <reason>"""

        session = self._require_login()
        tokens = shlex.split(line)
        if len(tokens) < 4:
            raise ValueError("用法：closure <hotel_id> <start> <end> <reason>")
        impact = self.application.catalog.register_closure(
            session,
            hotel_id=tokens[0],
            start_date=date.fromisoformat(tokens[1]),
            end_date=date.fromisoformat(tokens[2]),
            reason=" ".join(tokens[3:]),
        )
        print(
            f"停业区间已登记；受影响订单={len(impact.affected_orders)}；"
            "旧订单保持原状态。"
        )

    def do_exception(self, line: str) -> None:
        """exception <order_index> <resolution> <reason> <contact_note>"""

        session = self._require_login()
        if session.role not in {
            UserRole.HOTEL_STAFF,
            UserRole.PLATFORM_ADMIN,
        }:
            raise ValueError("当前操作需要酒店员工或管理员角色")
        tokens = shlex.split(line)
        if len(tokens) < 4:
            raise ValueError(
                "用法：exception <order_index> <resolution> "
                "<reason> <contact_note>"
            )
        order = self._order_at(self._parse_index(tokens[0]))
        record = self.application.exceptions.record_contact(
            session,
            order_id=order.order_id,
            reason=tokens[2],
            contact_note=tokens[3],
            resolution=ExceptionResolution(tokens[1]),
        )
        print(
            f"联系记录已保存：{record.exception_id}；"
            f"处理结果={record.resolution.value}"
        )
        self._refresh_orders()

    def do_exceptions(self, line: str) -> None:
        """exceptions <order_index> — 查看订单异常联系记录。"""

        session = self._require_login()
        order = self._order_at(self._index(line, "exceptions <order_index>"))
        records = self.application.exceptions.list_for_order(
            session,
            order.order_id,
        )
        if not records:
            print("没有无法履约联系记录。")
            return
        for record in records:
            print(
                f"{record.created_at.isoformat()}\t{record.reason}\t"
                f"{record.contact_note}\t{record.resolution.value}\t"
                f"处理人={record.handled_by}"
            )

    def do_reopen(self, line: str) -> None:
        """reopen <hotel_id> — 恢复营业。"""

        session = self._require_login()
        hotel_id = self._args(line, 1, "reopen <hotel_id>")[0]
        hotel = self.application.catalog.reopen_hotel(session, hotel_id)
        print(f"酒店已恢复营业：{hotel.hotel_id}")

    def do_expire_orders(self, line: str) -> None:
        """expire_orders — 管理员补处理到期待确认订单。"""

        session = self._require_role(UserRole.PLATFORM_ADMIN)
        count = self.application.fulfillment.expire_overdue(session)
        print(f"已处理超时订单 {count} 个。")

    def do_expire_changes(self, line: str) -> None:
        """expire_changes — 管理员补处理到期改期申请。"""

        session = self._require_role(UserRole.PLATFORM_ADMIN)
        count = self.application.changes.expire_overdue(session)
        print(f"已处理超时改期申请 {count} 个。")

    def do_quit(self, line: str) -> bool:
        """quit — 退出命令行。"""

        print("再见。")
        return True

    def do_exit(self, line: str) -> bool:
        """exit — 等同 quit。"""

        return self.do_quit(line)

    def do_EOF(self, line: str) -> bool:
        print()
        return True

    def do_help(self, arg: str) -> None:
        if arg:
            return super().do_help(arg)
        print(
            "通用：login <alias> <password> | whoami | logout | "
            "clock <ISO> | hotels <city> | rooms <hotel_id> | quit"
        )
        print(
            "顾客：search | offers | book | orders | show | cancel | "
            "change | contact"
        )
        print(
            "员工：orders | confirm | reject | checkin | checkout | "
            "extend | noshow | changes | approve | reject_change | logs | "
            "audit | stats | inventory | price | stock | suspend | closure | "
            "exception | exceptions"
        )
        print(
            "管理员：create_hotel | add_room | create_staff | reopen | "
            "stats <hotel_id> | orders <hotel_id> | expire_orders | "
            "expire_changes"
        )

    def _refresh_orders(self) -> None:
        if self.session is None:
            return
        if self.session.role is UserRole.CUSTOMER:
            self._orders = list(
                self.application.booking.list_customer_orders(self.session)
            )
        elif self.session.role is UserRole.HOTEL_STAFF:
            self._orders = list(
                self.application.fulfillment.list_hotel_orders(self.session)
            )

    def _print_orders(self) -> None:
        if not self._orders:
            print("没有可见订单。")
            return
        for index, order in enumerate(self._orders, start=1):
            print(
                f"[{index}] {order.order_no}\t{order.check_in}→"
                f"{order.check_out}\t{order.status.value}\t"
                f"房型={order.room_type_id}\t间数={order.room_count}\t"
                f"金额={order.total_price.amount}"
            )

    def _order_at(self, index: int) -> Order:
        if not self._orders:
            self._refresh_orders()
        if index < 1 or index > len(self._orders):
            raise ValueError("订单编号超出范围，请先执行 orders")
        return self._orders[index - 1]

    def _offer_at(self, index: int) -> RoomOffer:
        if index < 1 or index > len(self._offers):
            raise ValueError("房源编号超出范围，请先执行 search")
        return self._offers[index - 1]

    def _change_at(self, index: int) -> ChangeRequest:
        if not self._changes:
            raise ValueError("请先执行 changes")
        if index < 1 or index > len(self._changes):
            raise ValueError("改期申请编号超出范围")
        return self._changes[index - 1]

    def _require_login(self) -> SessionContext:
        if self.session is None:
            raise ValueError("请先执行 login")
        return self.session

    def _require_role(self, role: UserRole) -> SessionContext:
        session = self._require_login()
        if session.role is not role:
            raise ValueError(f"当前操作需要 {role.value} 角色")
        return session

    def _staff_action(self, line: str, command: str) -> None:
        self._require_role(UserRole.HOTEL_STAFF)
        self._index(line, f"{command} <order_index>")

    @staticmethod
    def _args(line: str, minimum: int, usage: str) -> list[str]:
        tokens = shlex.split(line)
        if len(tokens) < minimum:
            raise ValueError(f"用法：{usage}")
        return tokens

    @classmethod
    def _index(cls, line: str, usage: str) -> int:
        tokens = cls._args(line, 1, usage)
        return cls._parse_index(tokens[0])

    @staticmethod
    def _parse_index(text: str) -> int:
        value = int(text)
        if value <= 0:
            raise ValueError("编号必须从 1 开始")
        return value
