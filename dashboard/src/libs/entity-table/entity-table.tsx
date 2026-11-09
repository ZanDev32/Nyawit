import { useMemo } from "react";
import { Button } from "@marzneshin/common/components";
import { DataTableViewOptions } from "./components";
import { useTranslation } from "react-i18next";
import { useQuery } from "@tanstack/react-query";
import { ColumnDef } from "@tanstack/react-table";
import { EntityTableContext } from "./contexts";
import { TableSearch, DataTablePagination, EntityDataTable } from "./components";
import {
    usePrimaryFiltering,
    usePagination,
    useEntityTable,
    useVisibility,
    useSorting,
    type UseRowSelectionReturn,
    type FetchEntityReturn,
    type QueryKey,
    type EntityQueryKeyType,
    useFilters,
} from "./hooks";

export interface EntityTableProps<T> {
    columns: ColumnDef<T>[];
    primaryFilter: string;
    entityKey: string;
    rowSelection?: UseRowSelectionReturn;
    fetchEntity: ({ queryKey }: EntityQueryKeyType) => FetchEntityReturn<T>;
    onCreate?: () => void;
    onOpen?: (entity: any) => void;
}

export function EntityTable<T>({
    fetchEntity,
    columns,
    primaryFilter,
    rowSelection,
    entityKey,
    onCreate,
    onOpen,
}: EntityTableProps<T>) {
    const { t } = useTranslation();
    const columnPrimaryFilter = usePrimaryFiltering({ column: primaryFilter });
    const filters = useFilters();
    const sorting = useSorting();
    const visibility = useVisibility();
    const { onPaginationChange, pageIndex, pageSize } = usePagination({ entityKey });

    const query: QueryKey = [
        entityKey,
        {
            page: pageIndex,
            size: pageSize,
        },
        columnPrimaryFilter.columnFilters,
        {
            sortBy: sorting.sorting[0]?.id || "created_at",
            desc: sorting.sorting[0]?.desc || true,
        },
        { filters: filters.columnsFilter }
    ];

    const { data, isFetching } = useQuery({
        queryFn: fetchEntity,
        queryKey: query,
        initialData: { entities: [], pageCount: 1 },
    });

    const table = useEntityTable({
        data,
        columns,
        pageSize,
        pageIndex,
        rowSelection,
        visibility,
        sorting,
        onPaginationChange,
    });

    const contextValue = useMemo(
        () => ({ entityKey, table, data: data.entities, primaryFilter: columnPrimaryFilter, filters, isLoading: isFetching }),
        [entityKey, table, data.entities, filters, columnPrimaryFilter, isFetching],
    );

    return (
        <EntityTableContext.Provider value={contextValue}>
            <div className="flex w-full flex-col overflow-hidden rounded-xl border bg-card">
                <div className="flex flex-col gap-3 border-b p-4 md:flex-row-reverse md:items-center">
                    <div className="flex w-full flex-row items-center justify-end gap-2">
                        <DataTableViewOptions table={table} />
                        {onCreate && (
                            <Button aria-label={`create-${entityKey}`} onClick={onCreate}>
                                {t("create")}
                            </Button>
                        )}
                    </div>
                    <TableSearch />
                </div>
                <div className="w-full overflow-x-auto">
                    <EntityDataTable columns={columns} onRowClick={onOpen} />
                    <div className="border-t">
                        <DataTablePagination table={table} />
                    </div>
                </div>
            </div>
        </EntityTableContext.Provider>
    );
}
