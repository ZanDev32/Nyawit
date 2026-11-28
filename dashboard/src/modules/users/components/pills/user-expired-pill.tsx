import { type FC } from "react";
import { BooleanPill } from "@nyawit/common/components";
import { useTranslation } from "react-i18next";
import { UserProp } from "@nyawit/modules/users";

export const UserExpiredPill: FC<UserProp> = ({ user }) => {
    const { t } = useTranslation();
    return (
        <BooleanPill
            active={!user.expired}
            activeLabel={t('valid')}
            inactiveLabel={t('finished')}
        />
    )
}
