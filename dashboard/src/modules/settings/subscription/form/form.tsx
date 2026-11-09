import { zodResolver } from "@hookform/resolvers/zod";
import { useFieldArray, useForm } from "react-hook-form";
import { useTranslation } from "react-i18next";
import { schema } from "./schema";
import { RuleItem } from "./rule-item";
import {
    HStack,
    Button,
    Form,
    Sortable,
    ScrollArea,
    FormLabel,
    Separator,
    Awaiting,
    CheckboxField,
} from "@marzneshin/common/components";
import { Schema } from "./schema"
import { Overlay } from "./overlay"
import {
    ProfileTitleField,
    SupportLinkField,
    UpdateIntervalField,
    PlaceholderRemarkField,
} from "./fields";
import { NoRulesAlert } from "./no-rules-alert";
import {
    useSubscriptionSettingsQuery,
    useSubscriptionSettingsMutation,
} from "@marzneshin/modules/settings/subscription";
import { useEffect, useCallback } from "react";

export function SubscriptionRulesForm() {
    const { t } = useTranslation()
    const { data, isFetching } = useSubscriptionSettingsQuery()
    const subscriptionSettings = useSubscriptionSettingsMutation()
    const form = useForm<Schema>({
        resolver: zodResolver(schema),
        defaultValues: data,
    })

    const handleResetLocalChanges = useCallback(
        () => {
            form.reset(data)
        },
        [form, data],
    )

    const handleSubscriptionRulesDataUpdate = useCallback(
        () => {
            form.reset(data, {
                keepDirtyValues: true
            })
        },
        [form, data],
    )

    useEffect(() => {
        if (data) {
            handleSubscriptionRulesDataUpdate()
        }
    }, [data, handleSubscriptionRulesDataUpdate])

    const onSubmit = (data: Schema) => {
        subscriptionSettings.mutate(data)
    }

    const { fields, append, move, remove } = useFieldArray({
        control: form.control,
        name: "rules"
    })

    return (
        <Form {...form}>
            <form
                onSubmit={form.handleSubmit(onSubmit)}
                className="flex w-full max-w-4xl flex-col gap-6"
            >
                <section className="space-y-4">
                    <h3 className="text-sm font-semibold">
                        {t("page.settings.subscription-settings.profile-section-title", "Profile")}
                    </h3>
                    <ProfileTitleField />
                    <div className="flex flex-col gap-4 md:grid md:grid-cols-2">
                        <UpdateIntervalField />
                        <SupportLinkField />
                    </div>
                </section>
                <Separator />
                <section className="space-y-4">
                    <h3 className="text-sm font-semibold">
                        {t("page.settings.subscription-settings.template-section-title", "Template and placeholders")}
                    </h3>
                    <CheckboxField
                        name="template_on_acceptance"
                        label={t("page.settings.subscription-settings.template-on-acceptance")}
                    />
                    <PlaceholderRemarkField />
                    <CheckboxField
                        name="placeholder_if_disabled"
                        label={t("page.settings.subscription-settings.placeholder-if-disabled")}
                    />
                    <CheckboxField
                        name="shuffle_configs"
                        label={t("page.settings.subscription-settings.shuffle-configs")}
                    />
                </section>
                <Separator />
                <section className="space-y-4">
                    <div className="space-y-1">
                        <h3 className="text-sm font-semibold">
                            {t("page.settings.subscription-settings.subscription-title")}
                        </h3>
                        <p className="text-sm text-muted-foreground">
                            {t("page.settings.subscription-settings.subscription-desc")}
                        </p>
                    </div>
                    <Awaiting
                    isFetching={isFetching}
                    Skeleton={
                        <>
                            <Overlay />
                            <Overlay />
                            <Overlay />
                            <Overlay />
                        </>
                    }
                    isNotFound={fields.length === 0}
                    NotFound={<NoRulesAlert />}
                    Component={
                        <div className="space-y-1">
                            <Sortable
                                value={fields}
                                onMove={({ activeIndex, overIndex }) =>
                                    move(activeIndex, overIndex)
                                }
                            >
                                <div className="grid grid-cols-[2fr,1.3fr,0.25fr,0.25fr] items-center justify-start gap-2 my-2">
                                    <FormLabel>
                                        {t("pattern")}
                                    </FormLabel>
                                    <FormLabel>
                                        {t("result")}
                                    </FormLabel>
                                </div>
                                <ScrollArea className="flex flex-col w-full max-h-[400px] gap-2" type="always">
                                    {fields.map((field, index) => (
                                        <RuleItem
                                            field={field}
                                            index={index}
                                            onRemove={remove} />
                                    ))}
                                </ScrollArea>
                            </Sortable>
                        </div>
                    }
                    />
                </section>
                <HStack className="w-full flex-wrap justify-end gap-2">
                    <Button
                        type="button"
                        variant="destructive"
                        className="w-fit"
                        onMouseDown={handleResetLocalChanges}
                    >
                        {t("page.settings.subscription-settings.reset-local-changes")}
                    </Button>
                    <Button
                        type="button"
                        variant="outline"
                        className="w-fit"
                        onClick={() =>
                            append({
                                pattern: "",
                                result: "block",
                            })
                        }
                    >
                        {t("page.settings.subscription-settings.add-rule")}
                    </Button>
                    <Button type="submit" className="w-fit">
                        {t("submit")}
                    </Button>
                </HStack>
            </form>
        </Form>
    )
}
