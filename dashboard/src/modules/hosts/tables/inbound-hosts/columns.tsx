import { ColumnDef } from "@tanstack/react-table"
import { HostType } from "@nyawit/modules/hosts"
import {
    DataTableActionsCell,
    DataTableColumnHeader
} from "@nyawit/libs/entity-table"
import i18n from "@nyawit/features/i18n"
import {
    type ColumnActions
} from "@nyawit/libs/entity-table";
import {
    NoPropogationButton,
} from "@nyawit/common/components"

export const columns = (actions: ColumnActions<HostType>): ColumnDef<HostType>[] => ([
    {
        accessorKey: "remark",
        header: ({ column }) => <DataTableColumnHeader title={i18n.t('name')} column={column} />,
    },
    {
        accessorKey: "address",
        header: ({ column }) => <DataTableColumnHeader title={i18n.t('address')} column={column} />,
    },
    {
        accessorKey: "port",
        header: ({ column }) => <DataTableColumnHeader title={i18n.t('port')} column={column} />,
    },
    {
        id: "actions",
        cell: ({ row }) => {
            return (
                <NoPropogationButton row={row} actions={actions}>
                    <DataTableActionsCell {...actions} row={row} />
                </NoPropogationButton>
            );
        },
    }
]);
