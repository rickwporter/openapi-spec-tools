import pytest

from openapi_spec_tools.layout.merge import copy_node_properties
from openapi_spec_tools.layout.merge import copy_operations
from openapi_spec_tools.layout.merge import find_peers
from openapi_spec_tools.layout.merge import merge
from openapi_spec_tools.layout.merge import missing_operation_ids
from openapi_spec_tools.layout.types import LayoutNode
from openapi_spec_tools.layout.types import PaginationNames
from openapi_spec_tools.layout.types import ReferenceSubcommand

A = LayoutNode(
    command='main',
    identifier='main',
    children=[
        LayoutNode(command='a', identifier='A'),
        LayoutNode(command='b', identifier='B'),
    ]
)
B = LayoutNode(
    command='main',
    identifier='main',
    children=[
        LayoutNode(command='a', identifier='A'),
        LayoutNode(command='b', identifier='B'),
        LayoutNode(command='c', identifier='C'),
    ]
)
C = LayoutNode(
    command='main',
    identifier='main',
    children=[
        LayoutNode(command='b', identifier='B'),
        LayoutNode(command='c', identifier='C'),
        LayoutNode(command='d', identifier='D'),
    ]
)
D = LayoutNode(
    command='main',
    identifier='main',
    children=[
        LayoutNode(command='a', identifier='A'),
        LayoutNode(command='b', identifier='B', children=[
            LayoutNode(command='x', identifier='X'),
            LayoutNode(command='y', identifier='Y'),
        ]),
    ]
)
E = LayoutNode(
    command='main',
    identifier='main',
    children=[
        LayoutNode(command='a', identifier='A'),
        LayoutNode(command='b', identifier='B', children=[LayoutNode(command='x', identifier='X')]),
        LayoutNode(command='c', identifier='C', children=[LayoutNode(command='m', identifier='M')]),
    ]
)
F = LayoutNode(
    command='main',
    identifier='main',
    children=[
        LayoutNode(command='a', identifier='A', bugs=["blackfly", "mosquito"], hidden_fields=["left"]),
        LayoutNode(command='b', identifier='B'),
    ]
)
G = LayoutNode(
    command='main',
    identifier='main',
    children=[
        LayoutNode(command='a', identifier='A'),
        LayoutNode(command='c', identifier='C', pagination=PaginationNames(page_size="size")),
    ]
)
H = LayoutNode(
    command='main',
    identifier='main',
    children=[
        LayoutNode(command='a', identifier='A', bugs=["blackfly", "mosquito"], hidden_fields=["left"]),
        LayoutNode(command='c', identifier='C', pagination=PaginationNames(page_size="size")),
    ]
)
J = LayoutNode(
    command='main',
    identifier='main',
    children=[
        LayoutNode(command='a', identifier='A'),
        LayoutNode(command='b', identifier='B'),
        LayoutNode(
            command='c',
            identifier='C',
            children=[
                LayoutNode(command='x', identifier='X'),
                LayoutNode(command='y', identifier='Y'),
                LayoutNode(command='z', identifier='Z'),
            ],
        ),
    ]
)
K = LayoutNode(
    command='main',
    identifier='main',
    children=[
        LayoutNode(command='show', identifier='SHOW'),
        LayoutNode(
            command='hooks',
            identifier='hooks',
            children=[LayoutNode(command='create', identifier='HOOK')],
        ),
    ]
)
L = LayoutNode(
    command='main',
    identifier='main',
    children=[
        LayoutNode(
            command='v1',
            identifier='v1',
            children=[LayoutNode(command='show', identifier='SHOW')],
        ),
        LayoutNode(
            command='v2',
            identifier='v2',
            children=[
                LayoutNode(
                    command='folders',
                    identifier='v2_folders',
                    children=[
                        LayoutNode(command='list', identifier='FOLDER'),
                        LayoutNode(command='meta', identifier='FOLDER_META'),
                    ],
                ),
                LayoutNode(
                    command='hooks',
                    identifier='v2_hooks',
                    children=[LayoutNode(command='create', identifier='HOOK')],
                ),
            ],
        ),
    ]
)
M = LayoutNode(
    command='main',
    identifier='main',
    children=[
        LayoutNode(
            command='hooks',
            identifier='hooks',
            children=[LayoutNode(command='create', identifier='HOOK')],
        ),
        LayoutNode(command='show', identifier='SHOW'),
        LayoutNode(
            command='v2',
            identifier='v2',
            children=[
                LayoutNode(
                    command='folders',
                    identifier='v2_folders',
                    children=[
                        LayoutNode(command='list', identifier='FOLDER'),
                        LayoutNode(command='meta', identifier='FOLDER_META'),
                    ],
                ),
            ],
        ),
    ]
)
N = LayoutNode(command='solo', identifier='SOLO')
P = LayoutNode(
    command='main',
    identifier='main',
    children=[
        LayoutNode(
            command='v2',
            identifier='v2',
            children=[LayoutNode(command='keep', identifier='KEEP')],
        ),
    ],
)
Q = LayoutNode(
    command='main',
    identifier='main',
    children=[
        LayoutNode(
            command='wrap',
            identifier='wrap',
            children=[LayoutNode(command='keep', identifier='KEEP')],
        ),
        LayoutNode(
            command='v2',
            identifier='v2',
            children=[
                LayoutNode(
                    command='extra',
                    identifier='v2_extra',
                    children=[LayoutNode(command='new', identifier='NEW')],
                ),
            ],
        ),
    ],
)
R = LayoutNode(
    command='main',
    identifier='main',
    children=[
        LayoutNode(
            command='v2',
            identifier='v2',
            children=[
                LayoutNode(
                    command='extra',
                    identifier='v2_extra',
                    children=[LayoutNode(command='new', identifier='NEW')],
                ),
                LayoutNode(command='keep', identifier='KEEP'),
            ],
        ),
    ],
)


@pytest.mark.parametrize(
    ["node", "op_id", "expected"],
    [
        pytest.param(A, "foo", [], id="not-found"),
        pytest.param(A, "A", ["B"], id="single"),
        pytest.param(C, "C", ["B", "D"], id="multiple"),
        pytest.param(D, "X", ["Y"], id="nested"),
    ]
)
def test_find_peers(node: LayoutNode, op_id: str, expected: list[str]) -> None:
    assert expected == find_peers(node, op_id)


@pytest.mark.parametrize(
    ["original", "updates", "expected"],
    [
        pytest.param(A, B, B, id="add"),
        pytest.param(B, A, A, id="subtract"),
        pytest.param(C, B, B, id="add-sub"),
        pytest.param(D, E, E, id="nested"),
        pytest.param(F, G, H, id="props"),
        pytest.param(A, J, J, id="multi-children"),
        pytest.param(K, L, M, id="unmatched-root"),
        pytest.param(
            LayoutNode(command='main', identifier='main', children=[LayoutNode(command='a', identifier='A')]),
            N,
            LayoutNode(command='main', identifier='main', children=[N]),
            id="root-operation",
        ),
        pytest.param(P, Q, R, id="existing-root-child"),
    ]
)
def test_merge(original: LayoutNode, updates: LayoutNode, expected: LayoutNode) -> None:
    result = merge(original, updates)
    # NOTE: using dicts for easier comparison
    assert expected.as_dict() == result.as_dict()


@pytest.mark.parametrize(
    ["props", "src", "dst", "expected"],
    [
        pytest.param(
            [],
            LayoutNode(command='a1', identifier='A', bugs=["b1"]),
            LayoutNode(command='a2', identifier='A'),
            LayoutNode(command='a2', identifier='A'),
            id="no-props",
        ),
        pytest.param(
            ["bugs"],
            LayoutNode(command='a1', identifier='A', bugs=["b1"]),
            LayoutNode(command='a2', identifier='A'),
            LayoutNode(command='a2', identifier='A', bugs=["b1"]),
            id="single-prop",
        ),
        pytest.param(
            ["bugs", "command"],
            LayoutNode(command='a1', identifier='A', bugs=["b1"]),
            LayoutNode(command='a2', identifier='A'),
            LayoutNode(command='a1', identifier='A', bugs=["b1"]),
            id="multi-prop",
        ),
        pytest.param(
            ["sna", "foo", "bar"],
            LayoutNode(command='a1', identifier='A', extra={"sna": "string", "bar": True}),
            LayoutNode(command='a2', identifier='A', extra={"sna": 1, "foo": None}),
            LayoutNode(command='a2', identifier='A', extra={"sna": "string", "foo": None, "bar": True}),
            id="extras",
        ),
        pytest.param(
            ["bugs", "command"],
            LayoutNode(
                command='main1',
                identifier='main',
                bugs=["b2"],
                children=[
                    LayoutNode(command='aa', identifier='A', bugs=["b1"]),
                    LayoutNode(command='bb', identifier='B', children=[
                        LayoutNode(command='yy', identifier='Y', bugs=["b3"]),
                    ]),
                ]
            ),
            LayoutNode(
                command='main2',
                identifier='main',
                children=[
                    LayoutNode(command='a', identifier='A'),
                    LayoutNode(command='b', identifier='B', children=[
                        LayoutNode(command='x', identifier='X'),
                        LayoutNode(command='y', identifier='Y'),
                    ]),
                ]
            ),
            LayoutNode(
                command='main1',
                identifier='main',
                bugs=["b2"],
                children=[
                    LayoutNode(command='aa', identifier='A', bugs=["b1"]),
                    LayoutNode(command='bb', identifier='B', children=[
                        LayoutNode(command='x', identifier='X'),
                        LayoutNode(command='yy', identifier='Y', bugs=["b3"]),
                    ]),
                ]
            ),
            id="children",
        ),
    ]
)
def test_copy_node_properties(props: list[str], src: LayoutNode, dst: LayoutNode, expected: LayoutNode) -> None:
    assert expected == copy_node_properties(props, src, dst)


def test_copy_operations_keeps_destination() -> None:
    source = LayoutNode(
        command='main',
        identifier='main',
        children=[LayoutNode(command='list', identifier='listPets', bugs=['from-source'])],
    )
    destination = LayoutNode(
        command='main',
        identifier='main',
        children=[
            LayoutNode(command='list', identifier='listPets', bugs=['from-dest']),
            LayoutNode(command='show', identifier='showPet'),
        ],
    )
    original = destination.model_copy(deep=True)

    added = missing_operation_ids(source, destination)
    result = copy_operations(source, destination, added)

    assert added == []
    assert original.as_dict() == result.as_dict()
    assert original == destination
    assert source.as_dict() == LayoutNode(
        command='main',
        identifier='main',
        children=[LayoutNode(command='list', identifier='listPets', bugs=['from-source'])],
    ).as_dict()


def test_copy_operations_uses_given_ids() -> None:
    source = LayoutNode(
        command='main',
        identifier='main',
        children=[
            LayoutNode(command='list', identifier='listPets'),
            LayoutNode(command='show', identifier='showPet'),
            LayoutNode(command='delete', identifier='deletePet'),
        ],
    )
    destination = LayoutNode(
        command='main',
        identifier='main',
        children=[LayoutNode(command='list', identifier='listPets')],
    )
    result = copy_operations(source, destination, ['showPet'])
    expected = LayoutNode(
        command='main',
        identifier='main',
        children=[
            LayoutNode(command='list', identifier='listPets'),
            LayoutNode(command='show', identifier='showPet'),
        ],
    )
    assert expected.as_dict() == result.as_dict()


@pytest.mark.parametrize(
    ["source", "destination", "expected", "added"],
    [
        pytest.param(
            LayoutNode(
                command='main',
                identifier='main',
                children=[
                    LayoutNode(
                        command='pets',
                        identifier='pets',
                        children=[
                            LayoutNode(command='list', identifier='listPets'),
                            LayoutNode(
                                command='show',
                                identifier='showPet',
                                bugs=['b1'],
                                summary_fields=['name'],
                                pagination=PaginationNames(page_size='limit'),
                            ),
                        ],
                    ),
                ],
            ),
            LayoutNode(
                command='main',
                identifier='main',
                children=[
                    LayoutNode(
                        command='animals',
                        identifier='animals',
                        description='Custom',
                        children=[LayoutNode(command='list', identifier='listPets')],
                    ),
                ],
            ),
            LayoutNode(
                command='main',
                identifier='main',
                children=[
                    LayoutNode(
                        command='animals',
                        identifier='animals',
                        description='Custom',
                        children=[
                            LayoutNode(command='list', identifier='listPets'),
                            LayoutNode(
                                command='show',
                                identifier='showPet',
                                bugs=['b1'],
                                summary_fields=['name'],
                                pagination=PaginationNames(page_size='limit'),
                            ),
                        ],
                    ),
                ],
            ),
            ['showPet'],
            id='beside-peer',
        ),
        pytest.param(
            LayoutNode(
                command='main',
                identifier='main',
                children=[
                    LayoutNode(
                        command='group',
                        identifier='group',
                        children=[
                            LayoutNode(command='c', identifier='C'),
                            LayoutNode(command='a', identifier='A'),
                            LayoutNode(command='b', identifier='B'),
                        ],
                    ),
                ],
            ),
            LayoutNode(
                command='main',
                identifier='main',
                children=[
                    LayoutNode(
                        command='elsewhere',
                        identifier='elsewhere',
                        description='Moved',
                        children=[LayoutNode(command='b', identifier='B')],
                    ),
                ],
            ),
            LayoutNode(
                command='main',
                identifier='main',
                children=[
                    LayoutNode(
                        command='elsewhere',
                        identifier='elsewhere',
                        description='Moved',
                        children=[
                            LayoutNode(command='a', identifier='A'),
                            LayoutNode(command='b', identifier='B'),
                            LayoutNode(command='c', identifier='C'),
                        ],
                    ),
                ],
            ),
            ['C', 'A'],
            id='skip-missing-peer',
        ),
        pytest.param(
            LayoutNode(
                command='main',
                identifier='main',
                children=[
                    LayoutNode(
                        command='owners',
                        identifier='owners',
                        description='Keepers',
                        children=[
                            LayoutNode(command='create', identifier='createOwner'),
                            LayoutNode(command='delete', identifier='deleteOwner'),
                        ],
                    ),
                ],
            ),
            LayoutNode(
                command='main',
                identifier='main',
                children=[LayoutNode(command='list', identifier='listPets')],
            ),
            LayoutNode(
                command='main',
                identifier='main',
                children=[
                    LayoutNode(command='list', identifier='listPets'),
                    LayoutNode(
                        command='owners',
                        identifier='owners',
                        description='Keepers',
                        children=[
                            LayoutNode(command='create', identifier='createOwner'),
                            LayoutNode(command='delete', identifier='deleteOwner'),
                        ],
                    ),
                ],
            ),
            ['createOwner', 'deleteOwner'],
            id='new-command',
        ),
        pytest.param(
            LayoutNode(
                command='main',
                identifier='main',
                children=[
                    LayoutNode(
                        command='pets',
                        identifier='pets',
                        description='Manage pets',
                        children=[
                            LayoutNode(command='list', identifier='listPets'),
                            LayoutNode(
                                command='examine',
                                identifier='pets_examine',
                                description='Examine',
                                children=[LayoutNode(command='bp', identifier='checkBP')],
                            ),
                        ],
                    ),
                ],
            ),
            LayoutNode(
                command='main',
                identifier='main',
                children=[
                    LayoutNode(
                        command='pets',
                        identifier='pets',
                        description='Custom pets',
                        children=[LayoutNode(command='list', identifier='listPets')],
                    ),
                ],
            ),
            LayoutNode(
                command='main',
                identifier='main',
                children=[
                    LayoutNode(
                        command='pets',
                        identifier='pets',
                        description='Custom pets',
                        children=[
                            LayoutNode(
                                command='examine',
                                identifier='pets_examine',
                                description='Examine',
                                children=[LayoutNode(command='bp', identifier='checkBP')],
                            ),
                            LayoutNode(command='list', identifier='listPets'),
                        ],
                    ),
                ],
            ),
            ['checkBP'],
            id='existing-parent',
        ),
        pytest.param(
            LayoutNode(
                command='main',
                identifier='main',
                children=[LayoutNode(command='list', identifier='listPets')],
            ),
            LayoutNode(command='main', identifier='main'),
            LayoutNode(
                command='main',
                identifier='main',
                children=[LayoutNode(command='list', identifier='listPets')],
            ),
            ['listPets'],
            id='empty-destination',
        ),
        pytest.param(
            LayoutNode(command='solo', identifier='solo'),
            LayoutNode(command='main', identifier='main'),
            LayoutNode(
                command='main',
                identifier='main',
                children=[LayoutNode(command='solo', identifier='solo')],
            ),
            ['solo'],
            id='source-root-operation',
        ),
        pytest.param(
            LayoutNode(
                command='src',
                identifier='src',
                description='Source root',
                children=[LayoutNode(command='list', identifier='listPets')],
            ),
            LayoutNode(command='main', identifier='main', description='Dest'),
            LayoutNode(
                command='main',
                identifier='main',
                description='Dest',
                children=[
                    LayoutNode(
                        command='src',
                        identifier='src',
                        description='Source root',
                        children=[LayoutNode(command='list', identifier='listPets')],
                    ),
                ],
            ),
            ['listPets'],
            id='different-root',
        ),
        pytest.param(
            LayoutNode(
                command='main',
                identifier='main',
                children=[
                    LayoutNode(
                        command='pets',
                        identifier='pets',
                        description='Manage pets',
                        children=[LayoutNode(command='show', identifier='showPet')],
                    ),
                ],
            ),
            LayoutNode(
                command='main',
                identifier='main',
                children=[LayoutNode(command='weird', identifier='pets')],
            ),
            LayoutNode(
                command='main',
                identifier='main',
                children=[
                    LayoutNode(
                        command='pets',
                        identifier='pets',
                        description='Manage pets',
                        children=[LayoutNode(command='show', identifier='showPet')],
                    ),
                    LayoutNode(command='weird', identifier='pets'),
                ],
            ),
            ['showPet'],
            id='identifier-used-by-leaf',
        ),
        pytest.param(
            LayoutNode(
                command='main',
                identifier='main',
                children=[
                    LayoutNode(command='ref', identifier=None, reference=ReferenceSubcommand(package='pkg')),
                    LayoutNode(
                        command='named-ref',
                        identifier='namedRef',
                        reference=ReferenceSubcommand(package='other'),
                    ),
                    LayoutNode(
                        command='group',
                        identifier='group',
                        children=[LayoutNode(command='list', identifier='listPets')],
                    ),
                ],
            ),
            LayoutNode(command='main', identifier='main'),
            LayoutNode(
                command='main',
                identifier='main',
                children=[
                    LayoutNode(
                        command='group',
                        identifier='group',
                        children=[LayoutNode(command='list', identifier='listPets')],
                    ),
                ],
            ),
            ['listPets'],
            id='skip-references',
        ),
    ],
)
def test_copy_operations(
    source: LayoutNode,
    destination: LayoutNode,
    expected: LayoutNode,
    added: list[str],
) -> None:
    actual = missing_operation_ids(source, destination)
    result = copy_operations(source, destination, actual)
    assert added == actual
    assert expected.as_dict() == result.as_dict()
