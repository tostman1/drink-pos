"""Request models for the Drink POS API."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class PositiveIdModel(BaseModel):
    """Base class for request models carrying common identifier fields."""


class PinRequest(BaseModel):
    """Request carrying an admin PIN."""

    pin: str


class CashupRequest(PinRequest):
    """Request to preview or execute a cashup."""

    operation_id: str | None = None
    expected_revision: str | None = None


class AddDrinkRequest(PositiveIdModel):
    person_id: int
    item_id: int | None = None
    drink: str | None = None
    pin: str | None = None
    client_operation_id: str | None = None
    client_time: str | None = None
    device_info: str | None = None
    offline_queued: bool = False


class EditRequestIn(PositiveIdModel):
    person_id: int
    line_quantities: dict[str, int] | None = None
    changes: dict[str, int] | None = None
    reason: str | None = None
    correction_operation_id: str | None = None


class RoundRequestIn(PositiveIdModel):
    person_id: int
    quantity: int = 1
    reason: str | None = None


class PayRequest(PinRequest, PositiveIdModel):
    person_id: int
    approve_request_ids: list[int] = Field(default_factory=list)
    reject_request_ids: list[int] = Field(default_factory=list)
    approve_pending: bool = False
    reject_pending: bool = False
    payment_operation_id: str | None = None
    corrections_only: bool = False


class KassaPayRequest(PayRequest):
    expected_revision: str


class SelfPayRequest(PositiveIdModel):
    person_id: int
    expected_revision: str
    client_payment_id: str | None = None
    rounding_mode: str = "none"


class SumUpPairReaderRequest(PinRequest):
    pairing_code: str
    name: str | None = "Drink POS"


class MemberMessageAckRequest(PositiveIdModel):
    person_id: int
    message_id: int


class AdminAdjustItemRequest(PinRequest, PositiveIdModel):
    person_id: int
    delta: int
    item_id: int | None = None
    drink: str | None = None
    correction_operation_id: str | None = None
    correction_purpose: Literal["erroneous_booking"] | None = None
    correction_reason: str | None = None


class RoundCancellationRequest(PinRequest):
    round_unit_ids: list[int]
    correction_operation_id: str
    correction_reason: str


class RoundDeductionRequest(PinRequest):
    round_unit_id: int | None = None


class AdminChangeRequestDecision(PinRequest, PositiveIdModel):
    request_id: int
    decision: Literal["approve", "reject", "APPROVED", "REJECTED"]


class AdminRoundRequestDecision(AdminChangeRequestDecision):
    pass


class AdminPersonCreate(PinRequest):
    first_name: str | None = None
    last_name: str | None = None
    name: str | None = None


class AdminPersonUpdate(PinRequest, PositiveIdModel):
    person_id: int
    first_name: str | None = None
    last_name: str | None = None
    name: str | None = None
    active: bool = True


class AdminPersonDelete(PinRequest, PositiveIdModel):
    person_id: int


class AdminPersonHistoryRequest(PinRequest, PositiveIdModel):
    person_id: int
    limit: int = 200


class AdminMemberMessageCreate(PinRequest):
    title: str | None = None
    message: str
    person_ids: list[int]


class AdminMemberMessageArchive(PinRequest, PositiveIdModel):
    message_id: int


class AdminItemCreate(PinRequest):
    name: str
    short_label: str | None = None
    price: float | str
    purchase_price: float | str = 0
    purchase_price_eur: float | str | None = None
    active: bool = True
    admin_only: bool = False
    sort_order: int | None = None


class AdminItemUpdate(AdminItemCreate, PositiveIdModel):
    item_id: int | None = None
    old_name: str | None = None
    sort_order: int = 100


class AdminItemDelete(PinRequest, PositiveIdModel):
    item_id: int


class SettingsUpdateRequest(PinRequest):
    new_pin: str | None = None
    round_item_price_eur: float | str | None = None
    show_total_on_overview: bool | None = None
    show_person_popup_total: bool | None = None
    app_name: str | None = None
    tally_roughness: int | None = None
    overview_name_size_px: float | None = None
    overview_summary_size_percent: int | None = None
    show_summary_label_on_overview: bool | None = None
    overview_summary_label_text: str | None = None
    tally_size_percent: int | None = None
    show_sync_status: bool | None = None
    sync_status_size_percent: int | None = None
    enable_delete_requests: bool | None = None
    app_background_color: str | None = None
    person_card_background_color: str | None = None
    person_card_border_color: str | None = None
    person_card_border_width_px: int | None = None
    person_card_gap_px: int | None = None
    drink_feedback_enabled: bool | None = None
    drink_feedback_style: str | None = None
    drink_feedback_duration_ms: int | None = None
    drink_feedback_animation_intensity_percent: int | None = None
    drink_feedback_position: str | None = None
    drink_booking_sound_enabled: bool | None = None
    drink_booking_sound_preset: str | None = None
    drink_celebration_mode: str | None = None
    drink_celebration_condition_round: bool | None = None
    drink_celebration_condition_debt: bool | None = None
    drink_celebration_debt_threshold_eur: float | str | None = None
    drink_celebration_confetti_intensity_percent: int | None = None
    drink_celebration_sound_enabled: bool | None = None
    cost_warning_enabled: bool | None = None
    cost_warning_threshold_eur: float | str | None = None
    cost_warning_template: str | None = None
    cost_warning_show_on_overview: bool | None = None
    cost_warning_show_in_popup: bool | None = None
    payment_reminder_enabled: bool | None = None
    payment_reminder_threshold_eur: float | str | None = None
    payment_reminder_template: str | None = None
    payment_reminder_show_on_overview: bool | None = None
    payment_reminder_show_in_popup: bool | None = None
    cost_notice_show_on_overview: bool | None = None
    cost_notice_show_in_popup: bool | None = None
    member_messages_show_on_overview: bool | None = None
    member_messages_show_in_popup: bool | None = None


class ClientEventRequest(BaseModel):
    event_type: Literal["CONNECTION_LOST", "CONNECTION_RESTORED", "SYNC_COMPLETED"]
    page: str | None = None
    client_time: str | None = None
    last_sync_at: str | None = None
    device_info: str | None = None
    details: str | None = None


class TransactionFilterRequest(PinRequest, PositiveIdModel):
    name: str | None = None
    person_id: int | None = None
    action_type: str | None = None
    action_types: list[str] | None = None
    excluded_action_types: list[str] | None = None
    date_from: str | None = None
    date_to: str | None = None
    limit: int = 500


class ReportRequest(PinRequest):
    report_type: str = "consumption"
    group_by: str = "item"
    date_from: str | None = None
    date_to: str | None = None


class StatisticsRequest(PinRequest):
    scope: str = "today"
    date_from: str | None = None
    date_to: str | None = None
    include_admin_items: bool = False


class EventStartRequest(PinRequest):
    name: str


class EventAddDrinkRequest(PositiveIdModel):
    item_id: int
    quantity: int = Field(default=1, strict=True, ge=1, le=2147483647)
    event_id: int | None = None


class EventRemoveDrinkRequest(PositiveIdModel):
    item_id: int
    event_id: int | None = None


class EventQuantityAdjustmentRequest(PinRequest):
    event_id: int = Field(strict=True, gt=0)
    line_id: int = Field(strict=True, gt=0)
    quantity: int = Field(strict=True, ge=0, le=2147483647)
    expected_revision: int = Field(strict=True, ge=0)
    reason: str = Field(min_length=1, max_length=500)
    operation_id: str = Field(min_length=1, max_length=128)


class EventManualPositionRequest(PinRequest):
    event_id: int = Field(strict=True, gt=0)
    description: str = Field(min_length=1, max_length=180)
    quantity: Any
    unit: str = Field(min_length=1, max_length=40)
    unit_price_eur: Any
    operation_id: str = Field(min_length=1, max_length=128)


class EventEndPreviewRequest(PinRequest):
    line_discounts: dict[str, Any] = Field(default_factory=dict)
    total_discount_percent: Any = 0
    total_discount_eur: Any = None
    expected_event_id: int | None = Field(default=None, strict=True, gt=0)
    create_invoice: bool = False
    email_invoice: bool = False
    copy_invoice_to_sender: bool = False
    include_invoice_qr: bool = False
    external_recipient: bool = False
    external_recipient_name: str | None = None
    external_recipient_email: str | None = None
    external_recipient_address: str | None = None


class EventEndRequest(EventEndPreviewRequest):
    expected_revision: str | None = Field(default=None, strict=True, max_length=128)
    operation_id: str | None = Field(default=None, strict=True, min_length=1, max_length=128)


class InvoiceSettingsUpdateRequest(PinRequest):
    invoice_cashier_email: str | None = None
    invoice_recipient: str | None = None
    invoice_sender_name: str | None = None
    invoice_sender_address: str | None = None
    invoice_number_prefix: str | None = None
    invoice_iban: str | None = None
    invoice_logo_text: str | None = None
    invoice_footer_text: str | None = None
    invoice_place: str | None = None
    invoice_notes: str | None = None


class MailSettingsUpdateRequest(PinRequest):
    mail_test_recipient: str | None = None
    mail_smtp_provider: str | None = None
    mail_smtp_host: str | None = None
    mail_smtp_port: str | None = None
    mail_smtp_username: str | None = None
    mail_smtp_password: str | None = None
    mail_smtp_from: str | None = None
    mail_smtp_encryption: str | None = None
    mail_smtp_clear_password: bool = False


class MailTestRequest(PinRequest):
    recipient: str | None = None


class AgentBookDrinkRequest(PositiveIdModel):
    person_id: int
    item_id: int | None = None
    drink: str | None = None
    quantity: int = 1
    client_operation_id: str | None = None
    client_time: str | None = None
    device_info: str | None = None
    note: str | None = None


class AgentPersonRequest(PositiveIdModel):
    person_id: int


class AgentRoundRequest(RoundRequestIn):
    pass
